# constants/report

## Overview

Endpoints, query keys and polling for the post-interview report and report disputes.

## Interface

- `REPORT_ENDPOINTS`: `report(id)` and `disputes(id)` under `/api/v1/interviews/sessions/{id}/report`.
- `REPORT_QUERY_KEYS`: `report(id)`.
- `REPORT_POLLING`: `{ intervalMs: 5000, failedIntervalMs: 30_000 }`.

## Invariants

- `as const`.
- A failed grading keeps being retried on the server, so the failed interval is slower.

## Side Effects

- None.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
