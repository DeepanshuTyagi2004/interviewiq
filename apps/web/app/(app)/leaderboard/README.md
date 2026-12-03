# leaderboard route

## Overview

`/leaderboard`: the profile leaderboard (beta).

## Interface

- `page.tsx` default `LeaderboardPage()` renders `PageHeader` (eyebrow Beta) and `ProfileLeaderboard`.
- Subdirectories:
  - [_components](./_components/README.md): Profile leaderboard UI.

## Invariants

- Profile rankings are opt-in and same-level only, never a global cross-level comparison.

## Side Effects

- None directly.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
