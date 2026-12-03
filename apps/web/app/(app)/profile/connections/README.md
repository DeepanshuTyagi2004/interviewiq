# profile/connections route

## Overview

Legacy redirect.

## Interface

- `page.tsx` default `ProfileConnectionsRedirect()` redirects to `ROUTES.connections`.

## Invariants

- Kept so old links keep working.

## Side Effects

- HTTP redirect only.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
