# loops/components

## Overview

Per-JD loop UI: an xyflow canvas rendering a process graph in view or edit mode, round and info node cards, and the booking, reschedule and cancel dialogs with a slot picker.

## Interface

- `FlowCanvas` (props `FlowCanvasProps`: graph, mode `view|edit`, nodeStates, nodeResults, selectedId, onSelect, onGraphChange, onBookNode, bookBlocked, onDropPreset, insets) and `PALETTE_MIME`.
- `FlowNodes.tsx`: `RoundFlowNodeView`, `InfoFlowNodeView`, `retakeDate`, `nodeStateLabel`.
- `SlotDialog.tsx`: `BookRoundDialog`, `RescheduleDialog`, `useCancelWithToast`. `SlotPicker`.

## Invariants

- SlotPicker offers 14 days, 07:00 to 23:00 local (`SLOT_HOURS`); past slots and slots within 60 minutes of another held interview are disabled (mirrors the API). A reschedule ignores its own session.
- When `interviewBlocked`, dialogs and round cards show `InterviewAccessNote` instead of booking; the API enforces access.
- On a self-serve trial (`trialRoundsLeft` from `useCurrentUser` is a number) the booking dialog shows the rounds left and disables booking at 0. With no trial (null) it says nothing. Rescheduling is not affected.
- View mode nodes are not draggable or connectable. Edit mode refuses connections to non-round nodes, duplicates and cycles.
- Round numbers come from topological order, so moving a card never renumbers it.
- Palette drops accept only `info` or `catalogue|preset|round:<id>` payloads.

## Side Effects

- No direct network; booking goes through `features/interview` hooks (`useCreateSession`, `useRescheduleSession`, `useCancelSession`) and shows toasts.
- Imports `@xyflow/react/dist/style.css`; calls `fitView` and `setViewport`.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
