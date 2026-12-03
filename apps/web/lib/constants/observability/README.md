# constants/observability

## Overview

Endpoints for the admin resume-parse benchmark runs (ADMIN-only proxies; the browser never holds the internal key).

## Interface

- `RESUME_BENCH_ENDPOINTS`: `startRun` (`/api/v1/intelligence/resume/parse/run`), `runs`, `run(id)`.

## Invariants

- `as const`.

## Side Effects

- None.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
