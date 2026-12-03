# profile

## Overview

Client for the descriptive profile and its sources. `index.ts` is the barrel for the child directories.

## Interface

- [api](./api/README.md): profile read and connect or disconnect calls.
- [hooks](./hooks/README.md): `useProfile` and mutation hooks.
- [types](./types/README.md): `ProfileResponse` and fragment types.
- `index.ts` re-exports all of the above; it does not export a GitHub connect or any scoring or LinkedIn symbol.

## Invariants

- The profile contract is descriptive only; scores live in `features/profile-scoring`.

## Side Effects

- None in the barrel.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
