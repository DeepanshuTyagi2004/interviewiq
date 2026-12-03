# interview-live/controls

## Overview

The bottom control bar of the live room.

## Interface

- `BottomBar` component: mic toggle (`onToggleMic`), Ask interviewer (`onAsk`, shown only when `addressedCheckOn()` is true) and an End interview button (`onEnd`, after confirm). Props: `micOn`, `stream`, `onToggleMic`, `onEnd`, `onAsk`.

## Invariants

- End interview goes through a confirm step first (`confirming` state).

## Side Effects

- No network or storage. It calls `useSpeakingLevel(stream, micOn)`, so it opens an `AudioContext` and a `requestAnimationFrame` loop for the mic level meter.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
