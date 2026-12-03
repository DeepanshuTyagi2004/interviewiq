# interview-live/proctor

## Overview

Browser-side integrity signals for the live round: tab visibility, window blur, full screen, a second display, screen share, clipboard and paste rules, typing cadence and the "away" countdown. `useProctor` merges them into one weighted ledger and reports to the interviewer worker. Signals never pause the round. Camera checks live in the child directory.

## Interface

- `useProctor({ session, enabled })` returns `ProctorState` (ledger, outOfFullscreen, shareStopped, toast, away, foreignPaste).
- Hooks: `useFullscreen`, `useVisibility`, `useExternalDisplay`, `useScreenShared`, `useAwayCountdown` (with `countdownLabel`).
- `screenShare.ts`: `requestEntireScreen`, `stopScreenShare`, `isScreenShared`, `isPrompting`. `keyboardLock.ts`: `lockEscape`, `unlockKeys`, `enterFullscreen`.
- `ledger.ts`: `recordEvent`, `formatWeighted`, `WEIGHT`, `MERGE_WINDOW_MS = 1500`. `awayEpisode.ts`: `nextEpisode`, `countdown`, `limitSeconds`, `awayKinds`.
- `cadence.ts`: `createCadence`, `CadenceAggregator`, `classifyKey`. `localClipboard.ts`: `copyToRoom`, `judgePaste`, `clipboardRulesActive`, `CLIPBOARD_MARKER`. `editorClipboard.ts`: `attachEditorClipboard`, `attachRoomCopyGuard`, `attachRoomFieldGuard`.
- Components: `ProctorBars`, `ProctorBanner`; context: `ProctorActionsProvider`, `useProctorActions`.
- Child: [camera](./camera/README.md) on-device face and identity checks.

## Invariants

- Signals from one action merge into one ledger entry within `MERGE_WINDOW_MS` of the first signal, named by the highest-ranked kind (tab hidden over display, blur, share stopped, full screen exit).
- The proctor never pauses the round; the worker decides what an away episode costs.
- The first run counts an already-bad state; a display connected at the checks is a baseline, only a later rising edge counts.
- Blur is ignored while the screen-share picker is open; share loss counts only after a share existed.
- Cadence stores counts and timing per 5 s window only, never key identity or characters.
- Editor copy, cut, paste and drop are cancelled in capture phase so only the room's own buffer reaches the code; foreign text is blocked and reported by size.
- Screen share is kept for the round and never published to the room. Keyboard lock applies only in Chromium.
- Away, back and foreign-paste sends are swallowed while the connection is down (`safeSend`). The merged `proctor.event` send in `record` is not wrapped.
- Clipboard rules are enforced in production builds only; dev builds keep native copy and paste unless `NEXT_PUBLIC_ENFORCE_CLIPBOARD=1`. Dragging selected room text into the editor counts as a local paste, not foreign.

## Side Effects

- Window and document listeners (blur, focus, fullscreenchange, visibilitychange, screen change); timers and intervals cleaned on unmount.
- `session.send` of `proctor.event`, `proctor.away`, `proctor.back`.
- Fullscreen, `getDisplayMedia`, Keyboard Lock and `getScreenDetails` APIs; `navigator.clipboard.writeText`; `document.title` is changed during the countdown.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
