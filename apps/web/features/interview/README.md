# interview

## Overview

Client for the candidate's interview booking lifecycle (list, book, reschedule, cancel, retry prep, go live, end) plus pure display helpers for session status.

## Interface

- `api.ts`: `listMySessions`, `getSession`, `createSession`, `retryPrep`, `goLive`, `getLive`, `getLiveReadiness`, `warmLive`, `endLive`, `rescheduleSession`, `cancelSession` (under `/api/v1/interviews`).
- `hooks.ts`: `useMySessions`, `useCreateSession`, `useRescheduleSession`, `useCancelSession`, `useRetryPrep`, `useSession`, `useLiveState`, `isPreparing`.
- `presentation.ts`: `roundLabel`, `roundLength`, `statusMeta`, `isFinished`, `isJoinable`, `partitionSessions`, `formatSlot`, `bookingHref`, `parseBookingPrefill`, `sessionSteps`. `index.ts` exports types and hooks only.

## Invariants

- `isJoinable` only for PREP_READY with `liveAvailable`, or LIVE_IN_PROGRESS.
- Sessions list polls every 5 s and a session every 3 s while preparing.
- `parseBookingPrefill` drops an invalid jd id and unknown rounds silently.
- Round length shows only when the session has `roundMinutes`.

## Side Effects

- Mutations invalidate sessions and `["loops"]`; booking and cancelling also invalidate `["auth","me"]`, so the trial rounds left stay current; `goLive` mints a LiveKit token; `warmLive` is best effort; `endLive` is idempotent.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
