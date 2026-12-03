# constants/onboarding

## Overview

Endpoints, query keys and limits for the onboarding flow (resume parse and candidate profile).

## Interface

- `ONBOARDING_ENDPOINTS`: `resumeParse`, `resumeParseStart`, `resumeParseRun(runId)`, `candidateProfile` (under `/api/v1/users/me/...`).
- `ONBOARDING_QUERY_KEYS`: `candidateProfile`, `resumeParseRun(runId)`.
- `RESUME_PARSE_POLL_MS` = 2000.
- `RESUME_MAX_BYTES` = 6 MB.

## Invariants

- `RESUME_MAX_BYTES` mirrors the backend's 6 MB check; change both together.
- Endpoint and key objects are `as const`; the two numbers are plain constants.

## Side Effects

- None.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
