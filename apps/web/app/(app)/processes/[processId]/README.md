# processes/[processId] route

## Overview

`/processes/[processId]`: process editor.

## Interface

- `page.tsx` default `ProcessEditorPage({ params })` (async `params`: `processId`) renders `ProcessEditor`.

## Invariants

- `processId` is a process id.

## Side Effects

- None directly.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
