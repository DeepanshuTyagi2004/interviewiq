# constants/jobs

## Overview

Endpoints and query keys for the job (JD) catalogue, companies and per-JD fit.

## Interface

- `JOB_ENDPOINTS`: `list` (`/api/v1/jds`), `byId`, `companies` (`/api/v1/companies`), `fit` (`/api/v1/jd-fit`), `fitById`.
- `JOB_QUERY_KEYS`: `list(filters)`, `detail(id)`, `companies`, `fitList(filters)`, `fitDetail(id)`; filters are `{ company?, level?: EngineeringLevel, specialization? }`.

## Invariants

- Fit keys sit under the `"jobs"` root, so a catalogue refresh also invalidates fit.
- `level` uses the shared `EngineeringLevel` enum from [`../engineering-levels.ts`](../README.md).

## Side Effects

- None (type-only import).

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
