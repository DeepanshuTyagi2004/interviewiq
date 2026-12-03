# constants/loops

## Overview

Endpoints and query keys for per-JD loops, interview processes and targets.

## Interface

- `LOOP_ENDPOINTS`: `loops`, `loop(id)`, `processes`, `process(id)`, `duplicate(id)`, `official(jdId)`, `targets`, `target(jdId)`, `jdStatus(jdId)`.
- `LOOP_QUERY_KEYS`: `loops`, `loop`, `processes`, `process`, `official`, `targets`, `jdStatus`.

## Invariants

- `as const`; paths are under `/api/v1/loops`, `/api/v1/processes`, `/api/v1/targets`.
- Only the official, unedited process counts toward readiness; the constants only name routes, the server enforces that.

## Side Effects

- None.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
