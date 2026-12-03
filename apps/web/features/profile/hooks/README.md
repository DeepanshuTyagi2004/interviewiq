# profile/hooks

## Overview

TanStack Query hooks over the profile read and source connect and disconnect mutations.

## Interface

- `useProfile({ refetchInterval? })` (key `PROFILE_QUERY_KEYS.profile`), `useConnectLeetCode`, `useDisconnectGithub`, `useDisconnectLeetCode`, `useConnectPlatform(platform)`, `useDisconnectPlatform(platform)`.

## Invariants

- `useProfile` polls only when a caller passes `refetchInterval` (used to watch a sync turn SYNCED or FAILED).
- Every mutation invalidates the profile query on success.

## Side Effects

- Query invalidation; opt-in polling.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
