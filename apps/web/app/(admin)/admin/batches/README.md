# Admin Batches

## Overview

Placeholder screen: renders `<ComingSoon>` from `@/components/ds/ComingSoon` inside `<main className="flex-1">`. Nothing is wired to the API yet. Planned feature: a list of student batches (TODO in code).

## Interface

- Route `/admin/batches` (`page.tsx`), default export renders `<ComingSoon title=...>`.

## Invariants

- Reachable only through the `(admin)` layout, which requires a signed-in admin.
- Keep it a Server Component until real data is added.

## Side Effects

- None. No network calls, storage or mutations.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
