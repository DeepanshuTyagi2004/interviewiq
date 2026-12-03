# constants/admin

## Overview

Reserved module for admin-panel constants. `index.ts` is currently only `export {};` with a comment saying groups will be added as `ADMIN_<CATEGORY>`.

## Interface

- No exports yet. Admin user endpoints currently live in [`../intelligence`](../intelligence/README.md) as `ADMIN_USER_ENDPOINTS`.

## Invariants

- When groups are added they follow the `<MODULE>_<CATEGORY>` `as const` convention from the [parent README](../README.md).

## Side Effects

- None.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
