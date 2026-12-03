# interview-live/workspace

## Overview

The shared room state. `WorkspaceProvider` holds problem-panel state, routes interviewer instructions to the panel, editor and whiteboard adapters, and sends the candidate's notes, highlights and Ask selections.

## Interface

- `WorkspaceProvider`, `useWorkspace`, `useRoomState` (layout, slow), `useDirectOnly`; types `CodeApi`, `BoardApi`, `RoomView`, `Surface`, `Expanded`, `AskSelection`.
- `WorkspaceSplit` (`MIN_FRACTION` 0.12, `MAX_FRACTION` 0.8, `DEFAULT_FRACTION` 0.2).
- `panel.ts`: `panelReducer`, `cardFromWire`, `findQuote`, `occurrenceAt`, `markSegments`. `board.ts`: `summarizeScene`, `drawOrigin`, `skeletonsFor`. `codeOps.ts`: `LANGUAGES`, `resolveLine`, `insertionText`, `commentLines`, `starterText`.

## Invariants

- Every message gets an `ack` except `session.ending`, which LiveSessionProvider handles.
- `panel.highlight` with an unmatched quote is rejected `quote_not_found`; `code.*` and `board.*` before registration get `editor_not_ready` / `board_not_ready`, and restores wait in `pendingCode` / `pendingBoard`.
- Code inserts over 10 lines are refused; `resolveLine` searches within 5 lines and never matches a blank line.
- Callbacks are stable so editor and board mount effects do not re-register each render.
- The Ask selection clears on the candidate's next final transcript at or after it.

## Side Effects

- Sends `workspace.hello` (on mount and when the agent returns), acks, `board.snapshot` bytes, `panel.section_added`, `panel.highlight_added`, `ask.selection`.
- Subscribes to session message, board-restore, transcript and agent-state events; pointer capture and key resize in the split.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
