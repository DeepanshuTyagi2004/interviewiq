"""LLM client (OpenAI-compatible) for the extract + aggregate stages.

OpenRouterClient builds on it for the OpenRouter /chat/completions endpoint. We force JSON
output by salvaging the object from the reply text and tolerate the slips models make
(```json fences / preamble). Bounded concurrency keeps us under the provider's rate limits
while extracting many sources.

complete_json folds the system prompt into the user turn, which every OpenAI-shaped model accepts.
"""
from __future__ import annotations

import asyncio
import json
import logging
import math
import re
import time
from dataclasses import dataclass

import httpx

from app.config import Settings

logger = logging.getLogger(__name__)

_RATE_LIMIT_BACKOFF_SECONDS = 20    # fallback when the provider gives no retry-after hint
_TRANSPORT_BACKOFF_SECONDS = 5      # network blip / timeout — not rate-limited, so retry soon
_MAX_ATTEMPTS = 6
_MAX_COOLDOWN_SECONDS = 120         # waits longer than this = daily-limit territory -> give up fast
_COUNTDOWN_STEP = 10               # how often to log the cooldown countdown (seconds)

# Some models emit a reasoning preamble before the answer. The real answer follows </thought>
# (or </think>), so strip the block before salvaging JSON, else the brace scan grabs a `{` from
# inside the thought and fails.
# Group 2 captures the inner text so we can also surface it (LLM_CAPTURE_THOUGHTS).
_THINK_BLOCK = re.compile(r"<(think|thought)>(.*?)</\1>", re.DOTALL | re.IGNORECASE)


def extract_thought(content: str) -> str:
    """Join the inner text of any <think>/<thought> blocks (the model's reasoning). '' if none."""
    return "\n\n".join(m.group(2).strip() for m in _THINK_BLOCK.finditer(content)).strip()

# A 429 is paced by the cooldown handler below; keep EXTRACT_CONCURRENCY modest so bursts stay
# within the provider's rate limit.


class LLMError(RuntimeError):
    """LLM call failed after retries. Caller decides whether to drop the item or fail the combo."""

    reason: str | None = None

    def __init__(self, message: str, *, attempts: int = 0):
        super().__init__(message)
        self.attempts = attempts


def _reply_diagnostics(body, include_head: bool = False) -> dict:
    """Safe facts about a bad 200 reply for one log line: finish reasons, token counts, whether content is
    missing, the length of any reasoning text and, only when include_head is set (clients that do not retry: the review and
    blueprint prose), the first 300 chars of content. Never the key or the prompt."""
    out: dict = {"finish_reason": None, "content_missing": True}
    parts: list[str] = []
    if not isinstance(body, dict):
        out["line"] = "body is not a JSON object"
        return out
    choice = None
    choices = body.get("choices")
    if isinstance(choices, list) and choices and isinstance(choices[0], dict):
        choice = choices[0]
    message = choice.get("message") if choice else None
    message = message if isinstance(message, dict) else {}
    content = message.get("content")
    out["finish_reason"] = choice.get("finish_reason") if choice else None
    out["content_missing"] = not (isinstance(content, str) and content.strip())
    parts.append(f"finish_reason={out['finish_reason']}")
    parts.append(f"native_finish_reason={choice.get('native_finish_reason') if choice else None}")
    usage = body.get("usage") if isinstance(body.get("usage"), dict) else {}
    details = usage.get("completion_tokens_details")
    reasoning_tokens = details.get("reasoning_tokens") if isinstance(details, dict) else None
    parts.append(f"prompt_tokens={usage.get('prompt_tokens')} completion_tokens={usage.get('completion_tokens')}"
                 + (f" reasoning_tokens={reasoning_tokens}" if reasoning_tokens is not None else ""))
    if content is None:
        parts.append("content=null")
    elif isinstance(content, str):
        parts.append("content=empty" if not content.strip() else f"content_chars={len(content)}")
    else:
        parts.append(f"content=non-text({type(content).__name__})")
    reasoning = message.get("reasoning")
    if isinstance(reasoning, str):
        parts.append(f"reasoning_chars={len(reasoning)}")
    if include_head and isinstance(content, str) and content:
        parts.append(f"head={content[:300]!r}")
    out["line"] = " ".join(parts)
    return out


def _retry_plan(body: str, retry_after: str | None) -> tuple[float | None, str]:
    """From a 429 body (+ optional Retry-After header) work out how long to wait and which limit
    was hit, so we can log a precise cooldown and a human error. Returns (seconds, kind); seconds
    is None when the provider gave no hint (caller falls back to a default). The text needles match
    the usual provider wording; a body without them returns the default and still self-heals."""
    kind = "rate limit"
    for label, needle in (
        ("daily token limit (TPD)", "tokens per day"),
        ("per-minute token limit (TPM)", "tokens per minute"),
        ("daily request limit (RPD)", "requests per day"),
        ("per-minute request limit (RPM)", "requests per minute"),
    ):
        if needle in body:
            kind = label
            break
    wait: float | None = None
    if retry_after:
        try:
            wait = float(retry_after)
        except ValueError:
            wait = None
    if wait is None:
        m = re.search(r"try again in (?:(\d+)m)?([\d.]+)s", body)
        if m:
            try:
                wait = int(m.group(1) or 0) * 60 + float(m.group(2))
            except ValueError:
                pass
    if wait is not None and (not math.isfinite(wait) or wait < 0):
        wait = None
    return wait, kind


def parse_json(content: str) -> dict:
    """Extract JSON from model text, tolerating reasoning preambles (<think>/<thought> blocks,
    for models that always think), ```json fences / prose (grab the outermost
    {...}), and trailing commas. Raises ValueError if none found."""
    content = _THINK_BLOCK.sub("", content).strip()
    candidates = [content]
    start, end = content.find("{"), content.rfind("}")
    if start != -1 and end > start:
        candidates.append(content[start : end + 1])
    for cand in candidates:
        for attempt in (cand, re.sub(r",(\s*[}\]])", r"\1", cand)):
            try:
                return json.loads(attempt)
            except json.JSONDecodeError:
                pass
    raise ValueError("no valid JSON found")


async def gather_capped(coros: list, limit: int) -> list:
    """Run coros with at most `limit` in flight. Returns results in order; any coro that
    raises is captured as None (a junk source must not abort the whole stage)."""
    sem = asyncio.Semaphore(limit)

    async def _run(coro):
        async with sem:
            try:
                return await coro
            except Exception as exc:  # noqa: BLE001 — per-item isolation
                logger.warning("[llm] capped task failed (%s: %s)", type(exc).__name__, exc)
                return None

    return await asyncio.gather(*(_run(c) for c in coros))


@dataclass(frozen=True)
class LLMResult:
    """Everything one successful call produced. complete() keeps returning just (data, thought); the
    research trace uses complete_full() to also show the raw reply, token usage, key and attempts."""
    data: dict
    thought: str
    content: str
    usage: dict
    latency_ms: int
    key_index: int
    attempts: int
    model: str = ""
    provider: str = ""


class LLMClient:
    # Statuses that no retry or key rotation can fix (bad model id, no credit, bad key): fail at once.
    _FATAL_STATUSES: frozenset[int] = frozenset()

    def __init__(self, *, base_url: str, api_keys: list[str], model: str, timeout_seconds: float,
                  provider: str | None = None):
        if not api_keys:
            raise LLMError("No LLM API key is set. Refusing to start.")
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._model = model
        self._provider = provider or "openai-compatible"
        # Round-robin across keys (same model → same RPM each, so ~N×RPM total). `_next` spreads
        # load; `_cooldown_until[i]` is the monotonic time key i is rate-limited until (0 = free).
        self._keys = api_keys
        self._next = 0
        self._cooldown_until = [0.0] * len(api_keys)
        # False: a malformed or empty 200 raises at once instead of cooling and retrying (set by subclasses).
        self._retry_bad_reply = True
        # One shared client → HTTP keepalive, so extract's many calls per brief reuse connections
        # instead of redoing the TLS handshake every time. Auth is set per-request (per-key), not
        # on the client. Caller closes it (async with / aclose).
        self._client = httpx.AsyncClient(
            timeout=timeout_seconds,
            headers={"Content-Type": "application/json"},
            limits=httpx.Limits(max_keepalive_connections=10, keepalive_expiry=30.0),
        )

    def _acquire_key(self) -> tuple[int, float]:
        """Round-robin to the next key that isn't cooling down. Returns (index, wait): wait>0 means
        every key is rate-limited and the caller must sleep `wait`s before key `index` frees up.
        Sync + no await inside → asyncio runs it atomically, so concurrent callers can't race it."""
        now = time.monotonic()
        n = len(self._keys)
        for _ in range(n):
            i = self._next % n
            self._next += 1
            if self._cooldown_until[i] <= now:
                return i, 0.0
        i = min(range(n), key=lambda k: self._cooldown_until[k])   # all cooling → soonest-free key
        return i, max(0.0, self._cooldown_until[i] - now)

    async def aclose(self) -> None:
        await self._client.aclose()

    def _extra_payload(self) -> dict:
        """Provider-specific request fields merged into every chat call (none for a plain endpoint)."""
        return {}

    @property
    def routing_identity(self) -> dict:
        """Stable, nonsecret model identity for research cache and trace integration."""
        return {"provider": self._provider, "model": self._model}

    async def __aenter__(self) -> "LLMClient":
        return self

    async def __aexit__(self, *_exc) -> None:
        await self.aclose()

    async def complete_json(self, system: str, user: str, *, label: str = "llm") -> dict:
        """One chat call returning just the parsed JSON object. Thin wrapper over complete()."""
        data, _ = await self.complete(system, user, label=label)
        return data

    async def complete(self, system: str, user: str, *, label: str = "llm") -> tuple[dict, str]:
        """One chat call returning (parsed JSON object, reasoning text). See complete_full()."""
        result = await self.complete_full(system, user, label=label)
        return result.data, result.thought

    async def complete_full(self, system: str, user: str, *, label: str = "llm") -> LLMResult:
        """One chat call returning (parsed JSON object, reasoning text). The JSON is salvaged via
        parse_json (no strict json_object mode, see payload note); the reasoning is the
        <thought>/<think> preamble ('' if none). On ANY failure (transport, 429, or any other
        non-200) it logs a safe error category, cools the current key, and rotates to the next one;
        it only sleeps once every key is cooling. Raises LLMError with the last error once the
        attempt budget is spent. `label` tags the live-log lines. Returns LLMResult; complete() is the
        (data, thought) shorthand."""
        # fold the system prompt into the user turn: every OpenAI-shaped model accepts that.
        payload = {
            "model": self._model,
            "messages": [
                {"role": "user", "content": f"{system}\n\n{user}"},
            ],
            "temperature": 0.2,
            # Intentionally NOT using response_format=json_object: strict JSON mode is brittle across
            # providers (400s on a thinking preamble, silently dropping sparse sources). We let the
            # model answer freely and salvage the object with parse_json (fences / preamble / commas).
            **self._extra_payload(),
        }
        # ANY failure (transport, 429, or any other non-200) is treated the same: log its category,
        # cool the current key, and rotate to the next one. Rotation is the intended path, not a
        # real retry, so give each key its own attempt budget on top of the base — else a 5-key
        # fleet burns the budget just discovering they're all cooling.
        # ponytail: a persistent non-key error (e.g. a 400 from a bad payload/model id) will rotate
        # through every key before raising — slower, but it's now logged loudly so the cause is
        # visible rather than swallowed. Add a no-rotate allowlist for 400/404 if that ever bites.
        max_attempts = _MAX_ATTEMPTS + len(self._keys)
        attempt = 0
        last_error = "no attempts made"
        while True:
            key_i, wait = self._acquire_key()
            if wait > 0:   # every key is cooling — wait for the soonest to free up, or give up
                if wait > _MAX_COOLDOWN_SECONDS or attempt + 1 >= max_attempts:
                    raise LLMError(
                        f"all {len(self._keys)} LLM key(s) unavailable for {self._model} — soonest "
                        f"free in {wait:.0f}s"
                        f"{' (exceeds cap; likely a daily limit — retry later or add keys/upgrade tier)' if wait > _MAX_COOLDOWN_SECONDS else ' (out of retries)'}. "
                        f"Last error: {last_error}", attempts=attempt,
                    )
                await self._cooldown(wait, f"all {len(self._keys)} keys cooling", label)

            attempt += 1
            # cool_for/last_error get set by every failure branch below, then a single shared
            # "cool this key + rotate (or raise if out of attempts)" tail runs.
            _t0 = time.monotonic()
            bad_reason = None
            try:
                resp = await self._client.post(
                    self._url, json=payload, headers={"Authorization": f"Bearer {self._keys[key_i]}"}
                )
            except httpx.TransportError as exc:
                # Name WHICH transport error (ReadTimeout / ConnectError / RemoteProtocolError …):
                # a reasoning model running past OPENROUTER_TIMEOUT_SECONDS surfaces here as ReadTimeout,
                # not a 429 — the log must say so or it reads like a rate limit.
                last_error = f"transport error ({type(exc).__name__})"
                cool_for = _TRANSPORT_BACKOFF_SECONDS
            else:
                if resp.status_code == 200:
                    _body = None
                    try:
                        _body = resp.json()
                        content = _body["choices"][0]["message"]["content"]
                        if not isinstance(content, str):
                            raise ValueError("content is not text")
                        _usage = _body.get("usage") or {}
                        if not isinstance(_usage, dict):
                            raise ValueError("usage is not an object")
                    except (KeyError, IndexError, TypeError, ValueError):
                        last_error = "HTTP 200 but malformed body"
                        cool_for = _TRANSPORT_BACKOFF_SECONDS
                        bad_reason = "bad_reply"
                        _diag = _reply_diagnostics(_body, include_head=not self._retry_bad_reply)
                        if _diag.get("content_missing") and _diag.get("finish_reason") == "length":
                            bad_reason = "output_cap"
                            last_error = "HTTP 200 but output cap reached before any content"
                        logger.warning("[llm] %s — bad reply from %s: %s", label, self._provider, _diag["line"])
                    else:
                        try:
                            data = parse_json(content)
                        except ValueError:
                            # 200 but no salvageable JSON (e.g. a refusal / prose-only reply). Treat
                            # like a malformed body: cool, rotate, and ultimately raise LLMError — a
                            # bare ValueError must never escape complete() (callers only catch LLMError).
                            last_error = "HTTP 200 but no salvageable JSON"
                            cool_for = _TRANSPORT_BACKOFF_SECONDS
                            bad_reason = "bad_reply"
                            _diag = _reply_diagnostics(_body, include_head=not self._retry_bad_reply)
                            if _diag.get("content_missing") and _diag.get("finish_reason") == "length":
                                bad_reason = "output_cap"
                                last_error = "HTTP 200 but output cap reached before any content"
                            logger.warning("[llm] %s — bad reply from %s: %s", label, self._provider, _diag["line"])
                        else:
                            thought = extract_thought(content)
                            _llm_ms = int((time.monotonic() - _t0) * 1000)
                            _model = _body.get("model")
                            return LLMResult(
                                data=data, thought=thought, content=content, usage=_usage,
                                latency_ms=_llm_ms, key_index=key_i, attempts=attempt,
                                model=_model if isinstance(_model, str) and _model else self._model,
                                provider=self._provider,
                            )
                    if bad_reason and not self._retry_bad_reply:
                        err = LLMError(f"LLM failed ({self._model}). Last error: {last_error}", attempts=attempt)
                        err.reason = bad_reason
                        raise err
                elif resp.status_code == 429:
                    cool_for, kind = _retry_plan(resp.text or "", resp.headers.get("retry-after"))
                    cool_for = cool_for if cool_for is not None else _RATE_LIMIT_BACKOFF_SECONDS
                    last_error = f"429 {kind}"
                else:
                    last_error = f"HTTP {resp.status_code}"
                    cool_for = _TRANSPORT_BACKOFF_SECONDS
                    if resp.status_code in self._FATAL_STATUSES:
                        logger.warning("[llm] %s — %s from %s; not retrying", label, last_error, self._provider)
                        err = LLMError(f"LLM failed ({self._model}). Last error: {last_error}", attempts=attempt)
                        err.reason = f"http_{resp.status_code}"
                        raise err

            logger.warning("[llm] %s — key #%d failed: %s; payload=%dch; cooling %.0fs, rotating to next key",
                           label, key_i, last_error, len(system) + len(user), cool_for)
            self._cooldown_until[key_i] = time.monotonic() + cool_for
            if attempt >= max_attempts:
                err = LLMError(f"LLM failed after {attempt} attempts ({self._model}). "
                               f"Last error: {last_error}", attempts=attempt)
                if bad_reason:
                    err.reason = bad_reason
                raise err

    async def _cooldown(self, seconds: float, reason: str, label: str) -> None:
        """Sleep `seconds`, logging a countdown to the live console so a 429 isn't a silent stall."""
        logger.warning("[llm] %s — %s; cooling down %.0fs before retry", label, reason, seconds)
        remaining = seconds
        while remaining > 0:
            step = min(_COUNTDOWN_STEP, remaining)
            await asyncio.sleep(step)
            remaining -= step
            if remaining > 0:
                logger.info("[llm] %s — cooldown %.0fs remaining…", label, remaining)
        logger.info("[llm] %s — retrying now", label)


def build_task_llm_client(settings: Settings, tier: str, *, max_output_tokens: int | None = None,
                          deadline_seconds: float | None = None, reasoning: dict | None = None,
                          retry_bad_reply: bool = True) -> LLMClient:
    """An OpenRouter client on the tier's model ("fast" or "smart"). Raises LLMError when OPENROUTER_API_KEY is unset."""
    from app.llm.openrouter_client import OpenRouterClient

    return OpenRouterClient(settings, tier=tier, max_output_tokens=max_output_tokens, deadline_seconds=deadline_seconds,
                            reasoning=reasoning, retry_bad_reply=retry_bad_reply)


def build_llm_client(settings: Settings, *, tier: str = "fast") -> LLMClient:
    """OpenRouter on the tier's model, no output cap and no deadline."""
    return build_task_llm_client(settings, tier)


def build_research_llm_client(settings: Settings) -> LLMClient:
    """Research: fast tier, capped output, bounded by RESEARCH_LLM_DEADLINE_SECONDS."""
    return build_task_llm_client(settings, "fast", max_output_tokens=settings.research_max_output_tokens,
                                 deadline_seconds=settings.research_llm_deadline_seconds)


def build_profile_scoring_llm_client(settings: Settings, *, max_output_tokens: int | None = None) -> LLMClient:
    """Profile scoring: smart tier, bounded by PROFILE_SCORING_LLM_DEADLINE_SECONDS so one assessment answers in seconds."""
    return build_task_llm_client(settings, "smart",
                                 max_output_tokens=max_output_tokens or settings.profile_scoring_max_output_tokens,
                                 deadline_seconds=settings.profile_scoring_llm_deadline_seconds)


def build_resume_llm_client(settings: Settings) -> LLMClient:
    """Resume parsing: fast tier, capped output, bounded by RESUME_DEADLINE_SECONDS, reasoning per RESUME_REASONING (default off)."""
    from app.blueprint.llm import blueprint_reasoning_param

    return build_task_llm_client(settings, "fast", max_output_tokens=settings.resume_max_output_tokens,
                                 deadline_seconds=settings.resume_deadline_seconds,
                                 reasoning=blueprint_reasoning_param(settings.resume_reasoning))
