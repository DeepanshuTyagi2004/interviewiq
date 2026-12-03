# constants/profile

## Overview

Endpoints, query keys, polling and sync states for the Profile Builder and its source connections.

## Interface

- `PROFILE_ENDPOINTS`: `me`, `leetcodeConnection`, `githubConnection`, `githubAuthorize`, `platformConnection(platform)`.
- `PROFILE_QUERY_KEYS`: `profile`.
- `PROFILE_POLLING`: `syncIntervalMs` 5000.
- `PROFILE_SYNC_STATUS`: `syncing`, `synced`, `failed`, `degraded` (values `SYNCING`, `SYNCED`, `FAILED`, `DEGRADED`).

## Invariants

- `as const`; sync status values are the exact strings the API sends.

## Side Effects

- None.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
