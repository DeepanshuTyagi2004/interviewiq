# lib/hooks

## Overview

Small shared React hooks.

## Interface

- `useCurrentUser()`: `{ user, isAdmin, canInterview, interviewBlocked, isLoading }`; also `canInterviewRole(role)`, types `Role`, `CurrentUser`.
- `useDebounce(value, delay)`, `useMediaQuery(query)`, `useReducedMotion()`, `useInterval(callback, delay | null)`, `useScrollEdges(ref)` (`{ above, below }`).
- `useUser()`: a stub that always returns `user: null`; its comment is stale, prefer `useCurrentUser`.

## Invariants

- `useCurrentUser` uses query key `["auth","me"]`, runs only when authenticated, stale time 5 minutes. `canInterview` is false while loading; `interviewBlocked` is true only after a successful load with a role other than `CANDIDATE` or `ADMIN`. This is UI gating; the API enforces access.
- `useInterval` keeps the latest callback; `null` pauses it.

## Side Effects

- `useCurrentUser` GETs `USER_ENDPOINTS.me`. The others use timers, `matchMedia`, scroll listeners and `ResizeObserver`, all cleaned up.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
