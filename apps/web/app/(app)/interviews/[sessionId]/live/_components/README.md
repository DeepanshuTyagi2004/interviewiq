# interviews/[sessionId]/live/_components

## Overview

The live room: gates, checks, pre-join, live view and ended view, on top of `features/interview-live`.

## Interface

- `LiveRoom` (route entry; picks `MockRoom` in mock mode, else `LiveInterview`), `LiveInterview` (+ `LiveInterviewInner`, `MockRoom`; gates, `LiveSessionProvider`), `PrejoinView`, `ChecksView` (+ `MIN_ROOM_WIDTH`, `entryRefusal`), `FullscreenGate`, `LiveView`, `EndedView`, `RoomFrame` / `RoomCentered`, `RoomHeader`.
- `roomMeta.ts`: `RoomMeta`, `roomMetaFrom`, `roomEyebrow`, `formatElapsed`. `RoomMeta.roundType` picks the workspace's first surface.

## Invariants

- The room runs full screen and needs a desktop-width window; `FullscreenGate` only shows children while full screen.
- `LiveInterview` gates on the server's live state before mounting the provider: only `LIVE_IN_PROGRESS`, or `PREP_READY` with `liveAvailable`, enters; `COMPLETED` and `ABORTED_TECHNICAL` redirect to `/interviews/[sessionId]/report`; anything else shows a not-ready page. `LiveRoom` also turns off the app's zoom (`HudZoomOff`).
- When the server refuses entry (no interview access, the live-round limit, too many attempts), `ChecksView` passes the reason to the room's error page (`entryRefusal`); any other failure shows the general connection message.
- `RoomHeader` clock writes the DOM once a second so the room does not re-render.
- Proctoring (camera, screen share, keyboard lock, clipboard, external display) comes from `features/interview-live/proctor`; this folder only wires it.

## Side Effects

- Camera and microphone access, screen share, fullscreen requests, LiveKit session via `useLiveSession`, per-second timers, proctor events, a redirect to the report for finished sessions, and `useInterviewerReadiness` polling before and during the round (it also wakes the interviewer worker for this round while the candidate is on the instructions and checks).

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
