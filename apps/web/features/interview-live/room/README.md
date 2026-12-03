# interview-live/room

## Overview

`RoomStage.tsx` is the single presentational layout of the live room.

## Interface

- `RoomStage({ session, name, agentState, stream, micOn, transcript, cameraCheck? })` renders the conversation column and the work side (problem panel, editor or board, tool rail), switching between `talk` and `work` layouts from `useRoomState()`.

## Invariants

- In `talk` the work pane is `inert`, `aria-hidden` and invisible; it is never unmounted, so editor, board, panel and activity state survive layout changes.
- The work pane sits inside `ActivityPane`, so the pointer leaving the workspace is recorded.
- The slow notice is a `role="status"` live region.

## Side Effects

- None beyond a CSS transition (disabled under reduced motion).

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
