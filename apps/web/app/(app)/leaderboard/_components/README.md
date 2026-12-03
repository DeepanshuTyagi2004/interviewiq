# leaderboard/_components

## Overview

Profile leaderboard UI.

## Interface

- `ProfileLeaderboard`: uses `useProfileLeaderboard` and `useProfileScore` from `features/profile-scoring`.

## Invariants

- Shows same-level, opt-in rankings of the separate profile score; never mixed with interview results.

## Side Effects

- Queries only.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
