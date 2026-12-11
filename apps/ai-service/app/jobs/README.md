# jobs

## Overview

Background orchestration: the detailed brief-generation pipeline, question-bank collection and content generation, in-memory run stores for the admin consoles, and the in-process scheduler.

## Interface

- `brief_generation.py`: `run_brief_generation()`, `generate_one()`, `execute_tracked_run()`, `needs_regeneration()`, `derive_status()`, `any_combination_missing_brief()`, `PIPELINE_VERSION`.
- `question_collection.py`: `collect_questions()`, `execute_tracked_collection()`; `question_content.py`: `execute_tracked_generation()`.
- `run_store.py`: `RunStore`, `RUN_STORE`, `RunLogHandler`; `pipeline_runs.py`: `PipelineRunStore`, `RUNS`, `bind_run()`, `unbind_run()`, `PipelineRunLogHandler`.
- `scheduler.py`: `create_scheduler()`.

## Invariants

- The scheduler holds up to two jobs. `key-review-sweep` (interval `KEY_REVIEW_SWEEP_MINUTES`, default 30, 0 disables; `KEY_REVIEW_SWEEP_BATCH` keys per tick, default 10; `max_instances=1`, `coalesce=True`) reviews stored pending answer keys oldest first and logs one line per tick; a tick's exception is logged and swallowed. The other is added only when a research runner is passed in: company research (`id="company-research"`, `RESEARCH_CRON`, Asia/Kolkata, `max_instances=1`, `coalesce=True`). The old brief-generation interval job is disabled; brief generation runs only from the admin endpoint.
- A scheduled run that finds one still active is skipped, and a failure to start never kills the scheduler.
- Run stores are in memory with bounded log counts (`_MAX_LOGS`, in both stores) and, for `PipelineRunStore`, a bounded run count (`_MAX_RUNS`); they do not survive a restart.
- Question collection is granular, incremental and resumable; when the index is empty, content generation collects first.

## Side Effects

- Exa and LLM calls, GitHub/Kaggle fetches, MongoDB writes (briefs, questions, experiences) via `app/db`.
- Creates an APScheduler `AsyncIOScheduler` that runs on the service's event loop.

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
