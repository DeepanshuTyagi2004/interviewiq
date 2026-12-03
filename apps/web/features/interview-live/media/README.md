# interview-live/media

## Overview

Local and interviewer media for the room: the prejoin camera preview, the session's local media, mic activity, the self-view tile and the interviewer orb strip.

## Interface

- `useCameraPreview`: prejoin `getUserMedia` preview with independent mic and camera toggles.
- `useLocalMedia(session)`, `useSpeakingLevel(stream, enabled)` returns a boolean.
- `CameraTile`: mirrored self-view with a mic-gated speaking ring.
- `InterviewerStrip` and `agentStateToOrb`: orb in `work` (40 px) and `talk` (160 px) layouts.

## Invariants

- The preview owns its stream because `LiveSession.getLocalStream()` is null before connect; toggles only change that stream's tracks.
- `useCameraPreview` stops its stream's tracks on unmount, and releases a stream that arrives after unmount. `useLocalMedia` only reads the session's stream (`session.getLocalStream()`) and toggles it through the session; it does not stop it.
- Only the self-view is mirrored; the stream the interviewer receives is never flipped.
- The interviewer strip is one set of elements in both layouts, so the camera video never remounts.
- `srcObject` is assigned imperatively in an effect.

## Side Effects

- `navigator.mediaDevices.getUserMedia`, track `stop()` and `enabled` changes.
- `AudioContext` plus a `requestAnimationFrame` loop in `useSpeakingLevel`.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
