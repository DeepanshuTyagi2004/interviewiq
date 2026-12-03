# constants/blueprints

## Overview

Endpoints, query keys and polling for the admin "Interview prep" blueprint console (Intelligence area). All paths are under `/api/v1/intelligence/blueprints`.

## Interface

- `BLUEPRINT_ENDPOINTS`: `candidates`, `runs`, `bench` (strings) and `run`, `rerun`, `versions`, `diff`, `answerKeys` (functions of ids/slugs).
- `BLUEPRINT_QUERY_KEYS`: `candidates`, `runs`, `run`, `versions`, `diff`.
- `BLUEPRINT_POLLING`: `{ runningIntervalMs: 2500 }`.
- `BLUEPRINT_TRIGGERS`: `booking`, `reconcile`, `refresh`, `retry`, `bench`.
- `BLUEPRINT_STATUSES`: `running`, `completed`, `failed`, `cancelled`.

## Invariants

- Everything is `as const`.
- Ids are passed through `encodeURIComponent`; `answerKeys` encodes each slug segment separately.

## Side Effects

- None.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
