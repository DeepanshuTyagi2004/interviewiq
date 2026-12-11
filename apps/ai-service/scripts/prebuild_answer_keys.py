"""Pre-build the answer keys prep would otherwise build on the candidate's clock (spec 2026-12-11-prep-speed, section 1).

  .venv/bin/python scripts/prebuild_answer_keys.py --dry-run                 # counts per round type, no LLM call
  .venv/bin/python scripts/prebuild_answer_keys.py --limit 20                # build at most 20 missing keys (default)
  .venv/bin/python scripts/prebuild_answer_keys.py --all [--concurrency 4]   # build every missing key
  .venv/bin/python scripts/prebuild_answer_keys.py --round-type lld --slug <slug>
  .venv/bin/python scripts/prebuild_answer_keys.py --review-pending          # one pass, one review attempt per stored pending DSA key
  .venv/bin/python scripts/prebuild_answer_keys.py --review-pending --retry-failed   # first put review_failed keys back to pending

A key is missing when its cache id (round type, slug, content hash, key version) is not stored; a stored pending
key counts as present (--review-pending reviews those). DSA and online-assessment keys are not per level band (one
target each); system-design, lld, behavioural and hiring-manager keys get one target per band. The limit counts
attempts, failures included. Builds call OpenRouter (OPENROUTER_API_KEY) and write `answer_keys`; the cost line
reports OpenRouter's usage.cost summed over every call, failed attempts included (token totals when no call carried a cost).
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
from dataclasses import dataclass, field

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # run from anywhere: `app` is the sibling package

from app.blueprint import answer_keys, selection, store  # noqa: E402
from app.blueprint import prompts as P  # noqa: E402
from app.blueprint.llm import build_blueprint_llm, close_shared_review_llm  # noqa: E402
from app.blueprint.trace import RunTrace  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.db import mongo  # noqa: E402

DSA_TYPES = ("dsa", "online-assessment")
# A pool of "dsa" already holds the online-assessment docs, so DSA is listed once.
ROUND_TYPES = ("dsa", "system-design", "lld", "behavioural", "hiring-manager")
BANDS = tuple(sorted(set(P.LEVEL_BAND.values())))
PENDING_PASS_LIMIT = 100000      # one pass covers every pending key

Target = tuple[dict, str]   # (problem ref {round_type, slug}, band)


@dataclass
class Report:
    built: int = 0
    pending: int = 0                         # stored unreviewed (a DSA review did not complete); --review-pending finishes them
    skipped_cached: int = 0
    failed: list[tuple[str, str]] = field(default_factory=list)
    cost_usd: float | None = None            # None: the trace records tokens only
    per_key_usd: float | None = None
    prompt_tokens: int = 0
    completion_tokens: int = 0
    per_key_tokens: float = 0.0


async def plan_targets(round_types, bands, slug: str | None = None) -> list[Target]:
    """One (problem ref, band) per key the bank can need. DSA keys are not per band; the rest get every band."""
    out: list[Target] = []
    seen: set[tuple[str, str, str]] = set()
    for round_type in round_types:
        for doc in await selection.load_pool(round_type):
            if slug and doc["slug"] != slug:
                continue
            doc_type = doc["round_type"]
            for band in (("early",) if doc_type in DSA_TYPES else tuple(bands)):
                ident = (doc_type, doc["slug"], band)
                if ident not in seen:
                    seen.add(ident)
                    out.append(({"round_type": doc_type, "slug": doc["slug"]}, band))
    return out


def _usage(trace: RunTrace) -> tuple[int, int, float | None]:
    prompt = completion = 0
    cost: float | None = None
    for stage in trace.stages:
        for call in stage["llm_calls"]:
            tokens = call.get("tokens") or {}
            prompt += tokens.get("prompt") or 0
            completion += tokens.get("completion") or 0
            if isinstance(tokens.get("cost"), (int, float)):
                cost = (cost or 0.0) + float(tokens["cost"])
    return prompt, completion, cost


async def run(targets, *, limit: int = 20, all_: bool = False, concurrency: int = 4, settings=None, llm=None) -> Report:
    settings = settings or get_settings()
    llm = llm or build_blueprint_llm(settings)
    report = Report()
    sem = asyncio.Semaphore(max(1, concurrency))
    state = {"claimed": 0}

    async def one(ref: dict, band: str) -> None:
        async with sem:
            problem = await store.bank_problem(ref["round_type"], ref["slug"])
            if not problem or not problem.get("content"):
                report.failed.append((ref["slug"], "the problem has no stored content"))
                return
            version = P.key_version(problem["round_type"], band)
            key_id = store.answer_key_id(problem["round_type"], problem["slug"], problem.get("content_hash"), version)
            if await store.get_answer_key(key_id):     # reviewed, review_failed, legacy or pending: all present
                report.skipped_cached += 1
                return
            if not all_ and state["claimed"] >= limit:
                return
            state["claimed"] += 1
            trace = RunTrace("prebuild-answer-keys")     # never flushed: no run document is written
            key, hit = None, False
            try:
                key, hit = await answer_keys.key_for(llm, trace, problem, settings, bypass_cache=False, band=band)
            except Exception as exc:  # noqa: BLE001 - one bad problem never stops the batch
                report.failed.append((ref["slug"], f"{type(exc).__name__}: {exc}"[:300]))
            finally:     # spend counts even when the attempt failed
                prompt, completion, cost = _usage(trace)
                report.prompt_tokens += prompt
                report.completion_tokens += completion
                if cost is not None:
                    report.cost_usd = (report.cost_usd or 0.0) + cost
            if key is None:
                return
            if hit:
                report.skipped_cached += 1      # another run stored it between the check and the build
            elif problem["round_type"] in DSA_TYPES and not key.get("reviewed"):
                report.pending += 1
            else:
                report.built += 1

    await asyncio.gather(*(one(ref, band) for ref, band in targets))
    stored = report.built + report.pending
    if stored:
        report.per_key_tokens = (report.prompt_tokens + report.completion_tokens) / stored
        if report.cost_usd is not None:
            report.per_key_usd = report.cost_usd / stored
    return report


async def review_pending(settings, retry_failed: bool = False) -> dict:
    """One pass over the stored pending keys, one review attempt per key (a failure counts once toward its three).
    With retry_failed, keys marked review_failed go back to pending with no attempts counted before the pass."""
    reset = await store.reset_failed_reviews() if retry_failed else 0
    counts = await answer_keys.review_pending_keys(settings, limit=PENDING_PASS_LIMIT)
    return {**counts, "reset": reset} if retry_failed else counts


async def _dry_run(round_types, bands, slug) -> None:
    for round_type in round_types:
        targets = await plan_targets([round_type], bands, slug)
        missing = 0
        for ref, band in targets:
            problem = await store.bank_problem(ref["round_type"], ref["slug"])
            if not problem:
                continue
            key_id = store.answer_key_id(problem["round_type"], problem["slug"], problem.get("content_hash"),
                                         P.key_version(problem["round_type"], band))
            if not await store.get_answer_key(key_id):
                missing += 1
        print(f"{round_type}: {len(targets)} targets, {missing} missing")


def _print(report: Report) -> None:
    print(f"built {report.built}, pending review {report.pending}, already stored {report.skipped_cached}, failed {len(report.failed)}")
    for slug, reason in report.failed:
        print(f"  FAILED {slug}: {reason}")
    if report.cost_usd is not None:
        per = f" ({report.per_key_usd:.4f} per stored key)" if report.per_key_usd is not None else ""
        print(f"cost: ${report.cost_usd:.4f}{per}")
    print(f"tokens: {report.prompt_tokens} prompt + {report.completion_tokens} completion "
          f"({report.per_key_tokens:.0f} per stored key)")


async def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Pre-build answer keys.")
    ap.add_argument("--round-type", choices=ROUND_TYPES)
    ap.add_argument("--slug")
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--all", action="store_true", dest="all_")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--review-pending", action="store_true")
    ap.add_argument("--retry-failed", action="store_true", help="with --review-pending: reset review_failed keys to pending first")
    args = ap.parse_args(argv)
    settings = get_settings()
    round_types = [args.round_type] if args.round_type else list(ROUND_TYPES)
    await mongo.connect(settings)
    try:
        if args.dry_run:
            await _dry_run(round_types, BANDS, args.slug)
            return
        if not settings.openrouter_api_key:
            raise SystemExit("no key: set OPENROUTER_API_KEY")
        if args.review_pending:
            print(await review_pending(settings, retry_failed=args.retry_failed))
            return
        targets = await plan_targets(round_types, BANDS, args.slug)
        llm = build_blueprint_llm(settings)
        try:
            _print(await run(targets, limit=args.limit, all_=args.all_, concurrency=args.concurrency, settings=settings, llm=llm))
        finally:
            if hasattr(llm, "aclose"):
                await llm.aclose()
    finally:
        await close_shared_review_llm()
        await mongo.close()


if __name__ == "__main__":
    asyncio.run(main())
