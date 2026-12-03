# interview-live

## Overview

The live interview room: LiveKit session and state machine, workspace (problem panel, code editor, whiteboard), media, proctoring and the activity stream sent to the AI interviewer. The `workspace` text-stream contract is defined in `protocol/`.

## Interface

- `RoomLink`: a Next `Link` that requests full screen when the href ends in `/live`.
- `addressedCheckOn()`: true when `NEXT_PUBLIC_ADDRESSED_CHECK === 'on'`.
- Subdirectories:
  - [activity](./activity/README.md) candidate activity batching
  - [controls](./controls/README.md) bottom bar
  - [media](./media/README.md) camera preview, tiles, interviewer orb
  - [panel](./panel/README.md) problem panel
  - [proctor](./proctor/README.md) integrity signals, with [camera](./proctor/camera/README.md)
  - [protocol](./protocol/README.md) Zod message contract
  - [room](./room/README.md) room layout
  - [session](./session/README.md) LiveSession seam and state machine
  - [work](./work/README.md) editor, board, transcript
  - [workspace](./workspace/README.md) shared room state

## Invariants

- Full screen is requested only from the click handler (user gesture).
- `addressedCheckOn()` must match the ai-service `ADDRESSED_CHECK=on` setting.

## Side Effects

- `RoomLink` calls the Fullscreen API; `addressedCheckOn` reads `process.env`.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
