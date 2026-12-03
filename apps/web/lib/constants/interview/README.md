# constants/interview

## Overview

Constants for the mock-interview session flow: endpoints, query keys, polling, round options and the candidate-facing labels for prep and session status.

## Interface

- `MOCK_ROUND_MINUTES` (45): the maximum round length. `ROUND_MINUTES_LABEL` (`"30-45 min"`) is what a not-yet-booked round shows.
- `INTERVIEW_ENDPOINTS`: sessions, session, retryPrep, live, liveEnd, liveReadiness, liveWarm, reschedule, cancel (base `/api/v1/interviews/sessions`).
- `INTERVIEW_QUERY_KEYS`: `sessions`, `session`, `live`.
- `INTERVIEW_POLLING`: `sessionsIntervalMs` 5000, `sessionIntervalMs` 3000.
- `PREP_STEP_LABELS`: blueprint stage ids mapped to candidate-facing labels.
- `ROUND_OPTIONS`: dsa, system-design, lld, behavioural, hiring-manager (Online Assessment is deliberately excluded).
- `SESSION_STATUS_META`: label and tone for `SCHEDULED`, `PREP_QUEUED`, `PREP_READY`, `PREP_FAILED`.

## Invariants

- `ROUND_OPTIONS` values are typed with the generated `RoundType` (type-only import), so drift is a compile error.
- The real 30/35/40/45 minute draw happens on the API at booking; `MOCK_ROUND_MINUTES` is only the maximum.
- `SESSION_STATUS_META` is not `as const`; tone is `neutral | pending | ready | failed`.
- Candidate copy never names topics or problems.

## Side Effects

- None (type-only import).

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
