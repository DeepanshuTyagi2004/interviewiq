# loops/new route

## Overview

Legacy redirect.

## Interface

- `page.tsx` default `NewLoopPage()` redirects to `ROUTES.jobs`.

## Invariants

- A loop starts from a role.

## Side Effects

- Redirect only.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
