# interviews/[sessionId]/live route

## Overview

`/interviews/[sessionId]/live`: the live interview room.

## Interface

- `page.tsx` default `LiveInterviewPage({ params })` (async `params`: `sessionId`) renders `LiveRoom`.
- Subdirectories:
  - [_components](./_components/README.md): The live room: gates, checks, pre-join, live view and ended view, on top of `features/interview-live`.

## Invariants

- Only `LIVE_IN_PROGRESS`, or `PREP_READY` with `liveAvailable`, is enterable.

## Side Effects

- None directly.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
