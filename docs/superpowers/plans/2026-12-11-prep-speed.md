# Faster interview prep Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Cut blueprint prep from minutes to well under a minute by pre-building answer keys, failing the key review fast, overlapping independent stages, keeping the AI service awake, diagnosing malformed replies, and lowering prep reasoning if it passes a quality test.

**Architecture:** Changes sit in the AI service's LLM client (`app/llm/`), the blueprint answer-key and pipeline code (`app/blueprint/`), its scheduler (`app/jobs/`), two new scripts, and one API scheduler task. Behaviour for every other LLM task stays the same: new client options default to today's behaviour.

**Tech Stack:** Python 3.11, FastAPI, Motor/pymongo, APScheduler, pytest; Node 22 + TypeScript (Express API, Vitest).

**Spec:** `docs/superpowers/specs/2026-12-11-prep-speed-design.md` (read it first; its "Calls made after the builder check" section is binding).

## Global Constraints

- OpenRouter is the only LLM provider; every call goes through `app/llm/`.
- Do NOT run test suites (pytest, vitest, tsc, eslint): the owner runs them. Write the tests; skip "run" steps.
- Do NOT commit. Leave all changes in the working tree; the owner commits.
- Do not edit ai-service `.py` files while a prep run or the bench is in flight (Tasks 7-9 run prep).
- Hand-run commands that need env: `pnpm exec dotenvx run -- <cmd>` from the app folder.
- New settings and defaults: `BLUEPRINT_REASONING` = "" (no `reasoning` field), `BLUEPRINT_REVIEW_DEADLINE_SECONDS` = 60, `AI_SERVICE_KEEPALIVE_MS` = 600000 (0 disables), pending-review sweep every 30 min, at most 10 keys per tick, a key gives up after 3 failed reviews.
- Cache admission: a cache read serves a key without review work only when it is reviewed (`review_source` `llm` or `gate`, or a legacy document with no `review_state`).
- Never log the API key or the prompt text.

## Review Focus

1. A pending key found in the cache must not be regenerated (no new key, no sandbox run), only reviewed; a success upgrades the same document. Test owned by Task 2.
2. A review reply that is a 200 with null content must fail in one attempt (no cool-down/rotation, no transient retry, no repair round) and the prep continues. Test owned by Task 2 (through Task 1's flag).
3. A fallback swap during answer keys must leave personalization (and persona, if its inputs name problems) consistent with the final problem set. Test owned by Task 4.
4. A failure inside one of the overlapped stages must fail the run with that stage recorded as failed, not a different one. Test owned by Task 4.
5. The pre-build script without `--all` must stop after `--limit` keys even when more are missing. Test owned by Task 5.

---

### Task 1: LLM client options, diagnostics and blueprint settings

**Files:**
- Modify: `apps/ai-service/app/llm/client.py` (LLMClient retry loop ~lines 225-310)
- Modify: `apps/ai-service/app/llm/openrouter_client.py`
- Modify: `apps/ai-service/app/blueprint/llm.py` (`build_blueprint_llm`, add `build_review_llm`)
- Modify: `apps/ai-service/app/config.py` (near `blueprint_deadline_seconds`, line ~334)
- Modify: `apps/ai-service/app/llm/README.md`, `apps/ai-service/.env.example` (if it lists BLUEPRINT_*)
- Test: `apps/ai-service/tests/llm/test_openrouter_options.py` (new)

**Interfaces:**
- Produces: `OpenRouterClient(settings, *, tier, max_output_tokens=None, deadline_seconds=None, reasoning: dict | None = None, retry_bad_reply: bool = True)`; `build_task_llm_client(settings, tier, *, max_output_tokens=None, deadline_seconds=None, reasoning: dict | None = None, retry_bad_reply: bool = True)`.
- Produces: `blueprint_reasoning_param(setting: str) -> dict | None` in `app/blueprint/llm.py`: "" or whitespace → None; "none"/"off" → `{"enabled": False}`; otherwise `{"effort": setting}`.
- Produces: `build_blueprint_llm(settings)` passes `reasoning=blueprint_reasoning_param(settings.blueprint_reasoning)`; `build_review_llm(settings)` = smart tier, same output cap and reasoning, `deadline_seconds=settings.blueprint_review_deadline_seconds`, `retry_bad_reply=False`.
- Produces: settings `blueprint_reasoning: str` (alias `BLUEPRINT_REASONING`, default ""), `blueprint_review_deadline_seconds: float` (alias `BLUEPRINT_REVIEW_DEADLINE_SECONDS`, default 60, ge=5).
- Produces: `LLMError.reason` values `"bad_reply"` (malformed or unparseable 200) and `"output_cap"` (200 with null/empty content and `finish_reason == "length"`).

- [ ] **Step 1: Write the failing tests** (mock the HTTP transport as the existing `tests/llm` tests do)
  - `test_reasoning_field_sent_when_set`: client built with `reasoning={"effort": "low"}` → request JSON has `"reasoning": {"effort": "low"}`.
  - `test_no_reasoning_field_by_default`: default client → request JSON has no `reasoning` key.
  - `test_blueprint_reasoning_param`: `""`→None, `"none"`→`{"enabled": False}`, `"low"`→`{"effort": "low"}`.
  - `test_bad_reply_fails_once_when_retry_disabled`: `retry_bad_reply=False`, transport returns 200 `{"choices":[{"message":{"content":null},"finish_reason":"length"}],"usage":{}}` → raises LLMError after exactly 1 HTTP call, `reason == "output_cap"`, no sleep (patch `asyncio.sleep` and assert not awaited).
  - `test_bad_reply_still_retries_by_default`: same body, default client → more than 1 HTTP call before LLMError (today's behaviour).
  - `test_bad_reply_logs_diagnostics`: caplog on a malformed 200 → the warning contains `finish_reason=length`, `content=null`, the usage token counts, and does not contain the API key or the prompt text.
- [ ] **Step 2: Implement.** In the 200 branch, read `finish_reason` and `native_finish_reason` from `choices[0]`, `usage` (prompt, completion, `completion_tokens_details.reasoning_tokens` when present), whether content is null/empty, the length of `message.reasoning` if present, and the first 300 chars of content; log them in one warning line on a malformed/unparseable reply. Classify null/empty content with `finish_reason == "length"` as `output_cap`. When `retry_bad_reply` is False, raise `LLMError` (with `reason`) immediately for `bad_reply`/`output_cap` instead of cooling and rotating. `_extra_payload` adds `reasoning` when not None.
- [ ] **Step 3:** Document both settings and the two client options in `app/llm/README.md`.

### Task 2: Fail-fast review and pending keys

**Files:**
- Modify: `apps/ai-service/app/blueprint/answer_keys.py` (`_dsa_key`, `_review`, `key_for`)
- Modify: `apps/ai-service/app/blueprint/llm.py` (`structured`, `_complete`)
- Modify: `apps/ai-service/app/blueprint/store.py` (answer-key section ~line 300)
- Modify: `apps/ai-service/app/blueprint/pipeline.py` (a shared review client beside `shared_llm`, closed in `close_shared_llm`)
- Test: `apps/ai-service/tests/blueprint/test_answer_keys.py`

**Interfaces:**
- Consumes: `build_review_llm(settings)` (Task 1).
- Produces: `structured(..., transient_retries: int | None = None, repair: bool = True)`: None keeps `settings.blueprint_transient_retries`; `repair=False` gives one attempt. Defaults unchanged for every existing caller.
- Produces: `shared_review_llm(settings)` in `pipeline.py` (same singleton pattern as `shared_llm`).
- Produces: `key_for(llm, trace, problem, settings, *, bypass_cache, band="early", review_llm=None) -> tuple[dict, bool]`; when `review_llm` is None it uses `shared_review_llm(settings)`.
- Produces: store helpers `save_pending_answer_key(doc: dict) -> None` (sets `review_state="pending"`, `review_attempts=0`), `mark_key_reviewed(key_id: str, key: dict) -> None` (sets `key`, `review_state="reviewed"`, `reviewed_at`), `bump_review_attempt(key_id: str, error: str) -> int` (returns new count; sets `review_state="review_failed"` at 3), `pending_answer_keys(limit: int) -> list[dict]` (`review_state == "pending"`, oldest first).

- [ ] **Step 1: Write the failing tests** (fake LLM and in-memory store as the existing answer-key tests do)
  - `test_review_failure_keeps_unreviewed_key_and_saves_pending`: review client raises LLMError → `key_for` returns the verified key with `reviewed` False and cache_hit False; store holds one doc with `review_state == "pending"`.
  - `test_review_called_once_without_retry_or_repair`: review client raising LLMError is called exactly once.
  - `test_pending_cache_hit_reviews_without_regenerating`: store holds a pending key; generation LLM and sandbox must not be called; review succeeds → returned key `reviewed` True, cache_hit True, doc `review_state == "reviewed"`.
  - `test_pending_cache_hit_review_fails_returns_unreviewed`: same, review fails → unreviewed key returned, attempt count 1.
  - `test_reviewed_and_legacy_docs_served_without_review`: doc with `review_state="reviewed"` and a legacy doc with no `review_state` → returned, review client never called.
  - `test_review_failed_state_served_unreviewed_without_review`: doc with `review_state="review_failed"` → returned as is, no review call.
- [ ] **Step 2: Implement.** `_review` takes the review client and calls `structured(..., transient_retries=0, repair=False)`. `_dsa_key` passes it through. In `key_for`: cached doc → reviewed/legacy/`review_failed` → return it; `pending` → run `_review` on it, then `mark_key_reviewed` or `bump_review_attempt`. Fresh DSA key unreviewed → `save_pending_answer_key` and return it. The gate path (`review_source="gate"`) counts as reviewed. The admin view (`answer_keys_for`) returns `review_state` as stored.

### Task 3: Background review of pending keys

**Files:**
- Modify: `apps/ai-service/app/blueprint/answer_keys.py` (add `review_pending_keys`)
- Modify: `apps/ai-service/app/jobs/scheduler.py`, `apps/ai-service/app/main.py:86-90`, `apps/ai-service/app/jobs/README.md`
- Modify: `apps/ai-service/app/config.py` (`key_review_sweep_minutes` alias `KEY_REVIEW_SWEEP_MINUTES` default 30, 0 disables; `key_review_sweep_batch` alias `KEY_REVIEW_SWEEP_BATCH` default 10)
- Test: `apps/ai-service/tests/blueprint/test_answer_keys.py`, `apps/ai-service/tests/jobs/test_scheduler.py` (new or existing)

**Interfaces:**
- Consumes: Task 2 store helpers and `_review`.
- Produces: `review_pending_keys(settings, *, limit: int, review_llm=None) -> dict` returning `{"reviewed": n, "failed": n, "gave_up": n}`; reviews one key at a time with a throwaway `RunTrace`-like recorder (no run document written).
- Produces: `create_scheduler(exa, settings, research=None)` also adds interval job id `key-review-sweep` when `settings.key_review_sweep_minutes > 0`, `max_instances=1`, `coalesce=True`.

- [ ] **Step 1: Write the failing tests**
  - `test_sweep_reviews_pending_oldest_first_up_to_limit`: 12 pending, limit 10 → 10 review calls, oldest first.
  - `test_sweep_gives_up_after_three_failures`: a key failing on its third attempt → `review_state == "review_failed"`, counted in `gave_up`.
  - `test_scheduler_adds_sweep_without_research`: `create_scheduler(exa, settings, research=None)` with sweep minutes 30 → job `key-review-sweep` present; with 0 → absent.
- [ ] **Step 2: Implement**, logging one info line per tick with the counts; any exception in a tick is logged and swallowed.

### Task 4: Overlap persona and personalization with answer keys

**Files:**
- Modify: `apps/ai-service/app/blueprint/pipeline.py` (`_pipeline`, lines ~270-312; `_execute` failure handlers ~lines 215-235)
- Modify: `apps/ai-service/app/blueprint/trace.py` (`RunTrace`)
- Modify: `apps/ai-service/app/blueprint/README.md`
- Test: `apps/ai-service/tests/blueprint/test_pipeline_and_routes.py`

**Interfaces:**
- Produces: setting `blueprint_overlap_stages: bool` (alias `BLUEPRINT_OVERLAP_STAGES`, default True; False = today's sequential order).
- Produces: `RunTrace.failing_stage() -> str | None`: the last stage whose status is `running` (overlap-safe replacement for `trace.current` in `_execute`); `StageError` raised inside a stage records that stage. Add an optional `stage: str | None` attribute on `StageError` set where the stage is known; `_execute` uses `exc.stage or trace.failing_stage()`.

- [ ] **Step 1: Write the failing tests**
  - `test_persona_and_personalization_overlap_answer_keys`: fake LLM with per-label delays (keys 0.3 s, persona 0.2 s, personalization 0.2 s, playbooks 0.05 s) → run wall time < 0.6 s; trace shows persona started before answer_keys ended.
  - `test_swap_reruns_personalization_on_final_titles`: answer keys swap a problem → the personalization prompt of the final call names the swapped-in title, and the stored personalization comes from that call.
  - `test_overlapped_stage_failure_records_that_stage`: personalization raises StageError while answer keys are still running → run failed, `stage == "personalization"`, answer keys task cancelled.
  - `test_blueprint_identical_to_sequential_when_no_swap`: fixed seeds, no swap → blueprint document equal (ignoring ids, timestamps, durations) to one built with the overlap disabled (`BLUEPRINT_OVERLAP_STAGES=false`, a setting added for this test and as a kill switch, default true).
- [ ] **Step 2: Implement.** Compute everything persona needs (shape, realism seed, arc, timeboxes, traits, seniority, focus, habits, time_plan) before answer keys, as today but from the planned picks. Run three coroutines under `run_all`: answer keys, persona, personalization. After keys: if any `plan.swaps`, re-run personalization on the final titles, and re-run persona only if `time_plan(...)` output differs between planned and final picks. Then realism and playbooks as today.

### Task 5: Pre-build script

**Files:**
- Create: `apps/ai-service/scripts/prebuild_answer_keys.py`
- Modify: `apps/ai-service/scripts/README.md`, `apps/ai-service/docs/question-bank.md`
- Test: `apps/ai-service/tests/blueprint/test_prebuild_answer_keys.py`

**Interfaces:**
- Consumes: `selection.load_pool(round_type)`, `store.bank_problem`, `store.answer_key_id`, `store.get_answer_key`, `answer_keys.key_for`, `prompts.key_version`, `prompts.level_band`, Task 2's pending handling, Task 3's `review_pending_keys`.
- Produces: CLI `.venv/bin/python scripts/prebuild_answer_keys.py [--round-type T] [--slug S] [--limit 20] [--all] [--dry-run] [--concurrency N] [--review-pending]` and an importable `async def plan_targets(round_types, bands) -> list[tuple[problem_ref, band]]` plus `async def run(targets, *, limit, all_, concurrency) -> Report` where `Report` has `built, skipped_cached, failed: list[(slug, reason)], cost_usd, per_key_usd`.

- [ ] **Step 1: Write the failing tests**
  - `test_skips_cached_keys`: targets whose key id exists (reviewed or pending) are skipped.
  - `test_stops_at_limit_without_all`: 30 missing targets, limit 20, `all_=False` → exactly 20 built.
  - `test_all_ignores_limit`: same with `all_=True` → 30 built.
  - `test_dsa_targets_one_band_non_dsa_every_band`: DSA/online-assessment problems yield one target each (DSA keys are not per band); non-DSA yield one per band from `P.level_band` values.
- [ ] **Step 2: Implement.** Cost comes from each LLM result's `usage.cost` (OpenRouter); if absent, report token totals instead. `--dry-run` prints counts per round type only. `--review-pending` runs `review_pending_keys` until none are left (or a failure streak of 5).

### Task 6: API keepalive for the AI service

**Files:**
- Modify: `apps/api/src/config.ts` (beside `BLUEPRINT_RECONCILE_INTERVAL_MS`, line ~99), `apps/api/src/index.ts:41-50`
- Modify: `apps/api/.env.example`, `render.yaml` comment for the api service, `apps/api/src/README.md`
- Test: `apps/api/test/jobs/aiKeepalive.test.ts` (new)

**Interfaces:**
- Produces: `config.aiService.keepaliveMs` (env `AI_SERVICE_KEEPALIVE_MS`, default 600000, 0 disables); a `fixedDelay("ai-keepalive", () => c.aiService.health().then(() => undefined), { initialDelayMs: 30_000, delayMs })` task added inside the `config.schedulerEnabled` block when `keepaliveMs > 0`.
- Produces: `aiKeepaliveTask(c, config, log): ScheduledTask | null` in `apps/api/src/jobs/aiKeepalive.ts` so it is testable.

- [ ] **Step 1: Write the failing tests**: `returns null when keepaliveMs is 0`; `calls aiService.health on each tick` (fake timers); `a failing health() never throws out of the task`.
- [ ] **Step 2: Implement** and wire it in `index.ts`.

### Task 7: Reproduce and fix the malformed review reply

Needs Tasks 1-2. Runs paid calls (a few cents).

**Files:**
- Create: `apps/ai-service/scripts/repro_key_review.py`
- Modify (only if the cause is not the output cap): per finding; add the fix as a follow-up task in this plan.

- [ ] **Step 1:** The script loads `expression-add-operators` from the bank, builds its key prompt input from the cached or freshly generated key, sends `P.dsa_key_review` 5 times through a client with `retry_bad_reply=False` at the reasoning given by `--reasoning` (default "" = none sent), and prints per call: latency, finish_reason, content null/empty, completion and reasoning tokens, parse result.
- [ ] **Step 2:** Run it with `--reasoning ""` and `--reasoning low`. Record the table in the spec under a new "Findings" heading.
- [ ] **Step 3:** Expected: default reasoning shows `finish_reason=length` with null content on some calls and `low` does not. If so, no further code change (Task 1's `output_cap` path and Task 8 cover it). Otherwise write the follow-up task with the evidence and stop for review.

### Task 8: Reasoning test (bench + judge) and default decision

Needs Tasks 1-4 and a local stack: API and AI service on the host (no Docker), personas seeded (`seed-fit-personas.ts --apply`). Runs paid prep calls (about $1-2) and judge calls.

- [ ] **Step 1:** Baseline arm: start the AI service with `BLUEPRINT_REASONING=` (empty). From `apps/api`: `pnpm exec dotenvx run -- tsx scripts/dev/bench-blueprints.ts --only=C- --minutes=45 --concurrency=3 --out=.blueprint-audit/reasoning-none`. At least 12 completed runs; note the start time.
- [ ] **Step 2:** Judge it: from `apps/ai-service`: `pnpm exec dotenvx run -- .venv/bin/python scripts/judge_blueprints.py --since <start> --out .blueprint-judge/reasoning-none`.
- [ ] **Step 3:** Restart the AI service with `BLUEPRINT_REASONING=low`; repeat Steps 1-2 into `reasoning-low`. If `low` passes, repeat with `minimal`.
- [ ] **Step 4:** Compare per arm: median and p90 run time, per-stage medians (from `blueprint_runs.stages[].duration_ms`), failure rate, and each judge dimension's mean. Pass rule (spec item 6): median time drops by at least a third, no new failures, no dimension mean drops by more than 0.3. Same judge model for every arm.
- [ ] **Step 5:** Set the default of `blueprint_reasoning` in `app/config.py` to the fastest passing value, or leave "" if none pass. Write the comparison table into the spec's "Findings" heading.

### Task 9: Pre-build run

Needs Tasks 2, 3, 5 and the Task 8 decision (keys are built with the chosen reasoning).

- [ ] **Step 1:** `pnpm exec dotenvx run -- .venv/bin/python scripts/prebuild_answer_keys.py --dry-run` → record counts.
- [ ] **Step 2:** `... --limit 20` → record cost per key.
- [ ] **Step 3:** If cost per key ≤ $0.01: `... --all`, then `... --review-pending`. Otherwise stop and report the measured cost to the owner.
- [ ] **Step 4:** Record built, failed (with reasons), total cost in the spec's "Findings".

### Task 10: Docs

**Files:**
- Modify: `CLAUDE.md` (the "Interview blueprint" paragraph: one sentence on pre-built keys, fail-fast review, the sweep, overlap, keepalive and the reasoning setting with the Task 8 outcome), `apps/ai-service/app/blueprint/README.md`, `apps/ai-service/app/llm/README.md` (if not done in Task 1).

- [ ] **Step 1:** Update the docs with the final values and the date 2026-12-11.
