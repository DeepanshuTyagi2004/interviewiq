# interview-live/panel

## Overview

The problem panel: tabs per problem card, the statement with highlights and examples, sections and a notes box, plus a floating Highlight and Ask toolbar over a text selection.

## Interface

- `ProblemPanel` (`FLASH_MS = 1200`), `Statement`, `Sections`, `SelectionToolbar`.
- `toolbarPlacement.ts`: `placeToolbar`, `clippingAncestor`, `TOOLBAR_HEIGHT`, `TOOLBAR_GAP`, `TOOLBAR_HALF_WIDTH`.

## Invariants

- The toolbar goes above the selection when there is room, otherwise below; its left is clamped inside the box.
- The "think aloud" / "direct questions only" note shows only when `addressedCheckOn()` is true.
- A highlight anchors to the right copy of a repeated quote via `occurrenceAt`.
- An empty note is not saved; interviewer-authored sections get a brand border.

## Side Effects

- Records `ptr`, `sel` and `focus` activity through `useActivity().record`; document-level `selectionchange` listener.
- Highlight, Ask and add-note actions send `panel.highlight_added`, `ask.selection` and `panel.section_added` through the workspace context.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
