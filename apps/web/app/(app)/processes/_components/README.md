# processes/_components

## Overview

Process list and node-graph editor.

## Interface

- `ProcessesPage`, `ProcessList` (edit, start a track, duplicate, delete), `CreateProcessDialog`, `ProcessEditor` (`useProcess`, `useUpdateProcess`, `useOfficialProcess`, `useConfirmLoop`; `FlowCanvas`), `NodePalette`, `createNodeDragPreview`.

## Invariants

- Levels use the shared engineering-level enum.
- Round nodes come from `features/loops/presets`. Each round card in `NodePalette` shows which interviewer format it runs as (`presetFormatLine`).

## Side Effects

- Mutations: create, update, duplicate and delete processes, confirm a loop.
- `createNodeDragPreview` renders a single node for drag images and never snapshots the palette DOM.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
