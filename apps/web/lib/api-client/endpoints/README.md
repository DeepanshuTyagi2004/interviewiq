# lib/api-client/endpoints

## Overview

A re-export shim for interview API calls.

## Interface

- `listMySessions`, `getSession`, `createSession`, `retryPrep`, re-exported from `@/features/interview/api`.

## Invariants

- The implementations live in `features/interview/api`; do not duplicate them here.
- The dependency points from api-client to a feature module, which is the reverse of the usual direction.

## Side Effects

- None here; see `features/interview/api`.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
