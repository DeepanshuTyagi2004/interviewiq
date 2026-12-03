# constants/billing

## Overview

Reserved module for billing constants. `index.ts` is currently only `export {};`, a placeholder.

## Interface

- No exports yet.

## Invariants

- Billing and payment logic is on the project stop-and-ask list; ask the human before adding anything here.
- Future groups follow the `<MODULE>_<CATEGORY>` `as const` convention.

## Side Effects

- None.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
