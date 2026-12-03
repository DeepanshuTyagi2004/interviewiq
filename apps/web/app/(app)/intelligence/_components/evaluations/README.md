# intelligence/_components/evaluations

## Overview

Admin view of post-interview evaluation runs.

## Interface

- `EvaluationsTab`, `EvaluationRunList` (`useEvaluationRuns`; `evaluationRunTitle`, `EVALUATION_RUN_DOT`), `EvaluationRunDetail` (`useEvaluationRun`, `useRerunEvaluation`; `graderCallCount`).

## Invariants

- The selected run lives in `?evr=` (`run` is the research Runs tab, `bpr` is Interview prep).

## Side Effects

- `useRerunEvaluation` re-runs grading.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
