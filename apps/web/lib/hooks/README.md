# lib/hooks

## Overview

Small shared React hooks.

## Interface

- `useCurrentUser()`: `{ user, isAdmin, canInterview, interviewBlocked, trialRoundsLeft, isLoading }`; also `canInterviewRole(role)`, types `Role`, `CurrentUser`.
- `useDebounce(value, delay)`, `useMediaQuery(query)`, `useReducedMotion()`, `useInterval(callback, delay | null)`, `useScrollEdges(ref)` (`{ above, below }`).
- `useUser()`: a stub that always returns `user: null`; its comment is stale, prefer `useCurrentUser`.

## Invariants

- `useCurrentUser` uses query key `["auth","me"]`, runs only when authenticated, stale time 5 minutes. `canInterview` is the server's `canInterview` (it falls back to the role when an older API omits it) and is false while loading; `interviewBlocked` is true only after a successful load that says the user cannot interview. `trialRoundsLeft` is a number only for a plain user on a self-serve trial, else null. This is UI gating; the API enforces access.
- `useInterval` keeps the latest callback; `null` pauses it.

## Side Effects

- `useCurrentUser` GETs `USER_ENDPOINTS.me`. The others use timers, `matchMedia`, scroll listeners and `ResizeObserver`, all cleaned up.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
