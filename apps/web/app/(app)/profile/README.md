# profile route

## Overview

`/profile` (the user's profile) and its sub-routes.

## Interface

- `page.tsx` default `ProfilePage()` renders `ProfileView`.
- Sub-routes: `/profile/score` renders `ScoreExplainer`; `/profile/connections` redirects to `/connections`.
- Subdirectories:
  - [_components](./_components/README.md): Profile page UI: identity, resume details, connected sources and source snapshots.
  - [connections](./connections/README.md): Legacy redirect.
  - [score](./score/README.md): `/profile/score`: explains how the profile score works.

## Invariants

- The descriptive profile and the profile score stay separate contracts.

## Side Effects

- None directly.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
