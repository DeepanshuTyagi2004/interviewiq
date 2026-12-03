# settings/billing route

## Overview

`/settings/billing`: static billing page.

## Interface

- `page.tsx` default `SettingsBillingPage()`: a Plan card saying nothing is charged yet, and a Colleges card linking to `ROUTES.forColleges`.

## Invariants

- No billing logic exists here; do not add any without the owner's decision.

## Side Effects

- None.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
