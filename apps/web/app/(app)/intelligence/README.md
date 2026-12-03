# intelligence route

## Overview

`/intelligence`: the admin console, tabbed.

## Interface

- `page.tsx` default `IntelligencePage()`: wrapped in `RequireAdmin` and `Suspense`; tabs Companies, Runs, Problem bank, Interview prep, Evaluations, Diagnostics, Access, Live profile calculation. The active tab is `?tab=` (deep links via `parseDeepLink` / `deepLinkHref` from `features/research`).
- Subdirectories:
  - [_components](./_components/README.md): Admin console tabs and shared viewers.
  - [companies](./companies/README.md): Container for company admin routes.

## Invariants

- Admin only. Other deep-link params (`run`, `span`, `bpr`, `evr`) belong to individual tabs.

## Side Effects

- Tab changes call `router.replace` without scrolling.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
