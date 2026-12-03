# Onboarding Components (route-private)

## Overview

`SignOutButton`, the only way out of onboarding before it finishes.

## Interface

- `SignOutButton` (client): calls `logout()` from `useAuth`, then `router.replace(ROUTES.login)`.

## Invariants

- Stays available because the gate keeps unfinished users in onboarding.

## Side Effects

- Clears the session and redirects.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
