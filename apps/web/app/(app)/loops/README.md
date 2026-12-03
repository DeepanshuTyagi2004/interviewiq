# loops route

## Overview

`/loops` ("My tracks"): subscribed tracks, schedule and targets; plus per-loop detail and legacy redirects.

## Interface

- `page.tsx` default `LoopsPage()` renders `LoopsHub` in `Suspense`.
- Subdirectories:
  - [[loopId]](./[loopId]/README.md): `/loops/[loopId]`: one track.
  - [_components](./_components/README.md): Loop hub, loop detail, schedule and target tabs.
  - [new](./new/README.md): Legacy redirect.
  - [processes](./processes/README.md): Legacy redirect for processes.

## Invariants

- A loop starts from a role (`/jobs`), not from `/loops/new`.

## Side Effects

- None directly.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
