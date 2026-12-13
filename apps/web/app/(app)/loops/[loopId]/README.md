# loops/[loopId] route

## Overview

`/loops/[loopId]`: one track.

## Interface

- `page.tsx` default `LoopDetailPage({ params, searchParams })` (async `params`: `loopId`; async `searchParams`: optional `book`, a node id) renders `LoopDetail` with `bookNodeId`.

## Invariants

- `loopId` is a loop id.
- `?book=<nodeId>` only asks for that round's booking dialog; `LoopDetail` opens it only when the server says the round is available.

## Side Effects

- None directly.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
