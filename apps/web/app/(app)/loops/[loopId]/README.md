# loops/[loopId] route

## Overview

`/loops/[loopId]`: one track.

## Interface

- `page.tsx` default `LoopDetailPage({ params })` (async `params`: `loopId`) renders `LoopDetail`.

## Invariants

- `loopId` is a loop id.

## Side Effects

- None directly.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
