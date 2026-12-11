"""Structured LLM calls for the blueprint stages: the OpenRouter smart tier with a bounded quota wait and
transient retries; schema validation, one repair round with the exact errors, and a full trace record
per call."""
from __future__ import annotations

import asyncio
import json
from typing import Callable, TypeVar

from pydantic import BaseModel, ValidationError

from app.blueprint.trace import RunTrace, StageError
from app.config import Settings
from app.llm.client import LLMError

T = TypeVar("T", bound=BaseModel)

_QUOTA_MARKERS = ("quota", "rate limit", "429")
# One bad reply (truncated or malformed JSON) or a dropped connection should not fail a whole prep run:
# these are retried a few times with a short pause before the run gives up as `llm_unavailable`. The
# texts are the ones LLMClient raises, matched lower-case. A deadline overrun is not a glitch, and a
# fatal status (HTTP 402 and the other 4xx) matches nothing, so both are raised at once.
_TRANSIENT_MARKERS = ("no salvageable json", "malformed body", "transport error", "http 5")


def blueprint_reasoning_param(setting: str) -> dict | None:
    """The OpenRouter `reasoning` field for BLUEPRINT_REASONING: blank sends nothing, none/off disables it."""
    value = (setting or "").strip()
    if not value:
        return None
    if value.lower() in ("none", "off"):
        return {"enabled": False}
    return {"effort": value}


def build_blueprint_llm(settings: Settings):
    from app.llm.client import build_task_llm_client

    return build_task_llm_client(
        settings, "smart", max_output_tokens=settings.blueprint_openrouter_max_output_tokens,
        deadline_seconds=settings.blueprint_deadline_seconds,
        reasoning=blueprint_reasoning_param(settings.blueprint_reasoning))


def build_review_llm(settings: Settings):
    """Smart tier, same cap, its own reasoning setting (BLUEPRINT_REVIEW_REASONING), a shorter deadline, and a bad reply fails at once."""
    from app.llm.client import build_task_llm_client

    return build_task_llm_client(
        settings, "smart", max_output_tokens=settings.blueprint_openrouter_max_output_tokens,
        deadline_seconds=settings.blueprint_review_deadline_seconds,
        reasoning=blueprint_reasoning_param(settings.blueprint_review_reasoning), retry_bad_reply=False)


_REVIEW_LLM = None


def shared_review_llm(settings: Settings):
    """One review client for every run, so the connection pool is shared."""
    global _REVIEW_LLM
    if _REVIEW_LLM is None:
        _REVIEW_LLM = build_review_llm(settings)
    return _REVIEW_LLM


async def close_shared_review_llm() -> None:
    global _REVIEW_LLM
    if _REVIEW_LLM is not None:
        await _REVIEW_LLM.aclose()
        _REVIEW_LLM = None


def _is_quota(exc: Exception) -> bool:
    text = str(exc).lower()
    return any(m in text for m in _QUOTA_MARKERS)


def _is_transient(exc: Exception) -> bool:
    text = str(exc).lower()
    return any(m in text for m in _TRANSIENT_MARKERS)


async def _complete(llm, system: str, user: str, label: str, settings: Settings, *, transient_retries: int | None = None,
                    quota_retries: int | None = None):
    """One structured call with two independent retry budgets: quota waits (long pauses while a rate limit
    clears) and transient failures (short pauses, a bad reply or a dropped connection)."""
    quota_used = 0
    transient_total = settings.blueprint_transient_retries if transient_retries is None else transient_retries
    transient_left = transient_total
    quota_budget = min(settings.blueprint_quota_retries, 2) if quota_retries is None else quota_retries
    while True:
        try:
            return await llm.complete_full(system, user, label=label)
        except LLMError as exc:
            if _is_quota(exc) and quota_used < quota_budget:
                quota_used += 1
                await asyncio.sleep(min(60.0, 15.0 * quota_used))
            elif _is_transient(exc) and transient_left > 0:
                transient_left -= 1
                await asyncio.sleep(2.0 * (transient_total - transient_left))
            else:
                raise


def _errors(exc: ValidationError) -> list[str]:
    out = []
    for e in exc.errors()[:12]:
        loc = ".".join(str(p) for p in e.get("loc", ()))
        out.append(f"{loc}: {e.get('msg')}")
    return out


async def structured(llm, trace: RunTrace, stage: str, label: str, system: str, user: str, model: type[T],
                     settings: Settings, *, check: Callable[[T], list[str]] | None = None,
                     fail_code: str = "validation_failed", transient_retries: int | None = None,
                     repair: bool = True, quota_retries: int | None = None) -> T:
    """Call, validate (schema + `check`), repair once with the exact problems, then give up with
    `fail_code`. Every attempt is recorded on the trace. `transient_retries` None keeps the setting;
    `repair=False` makes one attempt only; `quota_retries` None keeps the setting."""
    prompt = user
    problems: list[str] = []
    last_valid: T | None = None
    for attempt in ((1, 2) if repair else (1,)):
        record: dict = {"label": label, "attempt": attempt, "system": system, "user": prompt}
        try:
            result = await _complete(llm, system, prompt, label, settings, transient_retries=transient_retries,
                                     quota_retries=quota_retries)
        except LLMError as exc:
            record.update(error=str(exc))
            trace.llm(stage, record)
            if last_valid is not None:
                # The first reply parsed but failed a check and the repair could not run: hand the
                # stage what we have (playbooks fill missing branches from the policy defaults).
                raise StageError(fail_code, f"{label}: repair unavailable ({exc}); " + "; ".join(problems)[:400],
                                 partial=last_valid) from None
            raise StageError("llm_unavailable", f"{label}: {exc}") from None
        record.update(raw=result.content, provider=getattr(result, "provider", None), model=result.model,
                      latency_ms=result.latency_ms, attempts=result.attempts,
                      tokens={"prompt": (result.usage or {}).get("prompt_tokens"),
                              "completion": (result.usage or {}).get("completion_tokens"),
                              "cost": (result.usage or {}).get("cost")})
        try:
            parsed = model.model_validate(result.data)
            last_valid = parsed
            problems = check(parsed) if check else []
        except ValidationError as exc:
            parsed, problems = None, _errors(exc)
        record.update(valid=not problems, validation_errors=problems)
        trace.llm(stage, record)
        if not problems and parsed is not None:
            return parsed
        # The excerpt stays small: prompt + output cap keep the repair call cheap.
        prompt = (user + "\n\nYour previous reply failed these checks:\n" + "\n".join(f"- {p}" for p in problems)
                  + "\n\nPrevious reply (truncated):\n" + json.dumps(result.data, ensure_ascii=False)[:2500]
                  + "\n\nReturn the COMPLETE corrected JSON object in the same format.")
    raise StageError(fail_code, f"{label}: " + "; ".join(problems)[:600], partial=last_valid)


async def run_all(coros) -> list:
    """gather() that cancels the siblings as soon as one fails (a failed run must stop spending calls)."""
    tasks = [asyncio.ensure_future(c) for c in coros]
    try:
        return await asyncio.gather(*tasks)
    except BaseException:
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        raise
