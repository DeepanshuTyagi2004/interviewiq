# dashboard route

## Overview

`/dashboard`: the signed-in home.

## Interface

- `page.tsx` default `DashboardPage()` renders `Dashboard` from `_components`.
- Subdirectories:
  - [_components](./_components/README.md): Client UI for the home page: greeting, quick tiles, next round, readiness, calendar, week agenda, recent results and researched companies.

## Invariants

- Thin server wrapper; all data loading is in `Dashboard`.

## Side Effects

- None directly.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
