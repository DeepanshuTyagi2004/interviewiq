# interviews/[sessionId]/_components

## Overview

Session detail UI: status, prep progress, briefing and the single next action.

## Interface

- `SessionDetail` (`useSession`, `useCurrentUser`), `PrepPanel` (+ `friendlySteps`, `FriendlyStep`), `PrepFailed`, `BriefingCard`, `SessionAction` (join/rejoin, retry prep, open debrief).

## Invariants

- `PrepPanel` labels never name topics, problems or difficulty.
- A ready round cannot be joined until `liveAvailable` is true on the session.
- A user without interview access (`interviewBlocked` from `useCurrentUser`) sees `InterviewAccessNote` in place of the join and rejoin actions, and the retry button is disabled.

## Side Effects

- Polling of session status through `useSession`; retry-prep mutation.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
