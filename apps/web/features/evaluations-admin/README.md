# evaluations-admin

## Overview

Admin diagnostics client for round-evaluation (grading) runs.

## Interface

- `api.ts`: `EVALUATION_ENDPOINTS`, `listEvaluationRuns`, `getEvaluationRun`, `rerunSessionEvaluation`.
- `hooks.ts`: `useEvaluationRuns` (key `["evaluations","runs",filters]`), `useEvaluationRun`, `useRerunEvaluation`. `types.ts`: run, grade, disagreement and arithmetic types from the schema.

## Invariants

- Re-grade creates a fresh run with trigger `admin`.
- Queries poll every 2500 ms while any run is running. Query keys are literal arrays here.

## Side Effects

- Rerun starts server-side grading and invalidates all `["evaluations"]` queries.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
