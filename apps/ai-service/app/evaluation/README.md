# evaluation

## Overview

Module 04: the post-interview report, round score and outcome (docs: `docs/evaluation.md`; spec `docs/superpowers/specs/2026-10-18-post-interview-report-design.md`). When a round ends, a background run grades each part with two LLM graders (a third breaks ties), then plain code computes one 0-10 score, a verdict and an outcome (passed, below_pass, auto_fail, unscorable) and stores the report as the session's next version. The pass mark, cooldown and readiness live in the API (`apps/api/src/domain/evaluation.ts`), not here. Weights, grader prompts and the grading model are owner-reviewable drafts.

## Interface

- `api.py`: `POST /evaluations/runs`, `GET /evaluations/runs/{run_id}`, `POST /evaluations/runs/{run_id}/cancel`, `GET /evaluations/sessions/{session_id}`; admin: `GET /admin/evaluations/runs`, `GET /admin/evaluations/runs/{run_id}`, `POST /admin/evaluations/runs/{run_id}/rerun`.
- `pipeline.py`: `start_run()`, `cancel_run()`, `RunError`.
- `graders.py`: `grade_part()`, `find_disagreements()`, `merge_grades()`, `check_citations()`, `build_eval_chats()`, `GradingError`.
- `inputs.py`: `build_parts()`, `visible_transcript()`, `delivery_stats()`, `adjustment_inputs()`.
- `score.py`: `compute()`, `verdict_for()`, `adjustments()`, `merge_score()`, `ScoreResult`; `weights.py`: `areas_for()`, `EVAL_WEIGHTS_VERSION`, `EVAL_VERSION`.
- `report.py`: `build_report`, `unscorable_report()`, `auto_fail_reason()`; `practice.py`: `suggest()`; `prompts.py`: grader, synthesis and dispute prompts (DRAFT); `models.py`: request and grade models; `topics_util.py`.
- `store.py`: `save_evaluation()`, `current_evaluation()`, `insert_run()`, `recover_interrupted_runs()`, `purge()`; collections `evaluation_runs`, `round_evaluations`.

## Invariants

- `score.py`, `report.py` and `weights.py` are pure (no I/O, no LLM); the score is computed by code from validated grades.
- Every stored report carries `EVAL_WEIGHTS_VERSION` and `EVAL_VERSION` so it can be recomputed.
- Every report point must tie to a quoted moment; `check_citations()` rejects ungrounded ones.
- One running run per session (store index); runs are cancellable and time out (`EVALUATION_RUN_TIMEOUT_SECONDS`).
- A dispute re-check never lowers a score.
- Practice suggestions return only slug, title and difficulty, never a problem statement.
- Delivery notes use words and timing only, never audio.

## Side Effects

- LLM calls (`EVALUATION_MODEL`, optional `EVALUATION_MODEL_B` and `EVALUATION_TIEBREAK_MODEL`) via OpenRouter.
- Writes `evaluation_runs` and `round_evaluations` in MongoDB; reads the problem bank for practice suggestions.
- Runs in the background after the API starts a run.

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
