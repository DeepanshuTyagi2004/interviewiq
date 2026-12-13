# interview-live/controls

## Overview

The bottom control bar of the live room.

## Interface

- `BottomBar` component: mic toggle (`onToggleMic`), Ask interviewer (`onAsk`, shown only when `addressedCheckOn()` is true) and an End interview button (`onEnd`, after confirm). Props: `micOn`, `stream`, `onToggleMic`, `onEnd`, `onAsk`.

## Invariants

- End interview goes through a confirm step first (`confirming` state).
- Ask interviewer is an outlined button with an icon and a hint (`title`). After a press it reads as pressed (`aria-pressed`, filled) for `ASKED_MARK_MS` (4 s) and a screen-reader status says "Your next words go to the interviewer." It still shows only when `NEXT_PUBLIC_ADDRESSED_CHECK` is `on`.

## Side Effects

- No network or storage. It calls `useSpeakingLevel(stream, micOn)`, so it opens an `AudioContext` and a `requestAnimationFrame` loop for the mic level meter. One timer clears the Ask mark.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
