# processes route

## Overview

`/processes`: custom interview processes and their editor.

## Interface

- `page.tsx` default `InterviewProcessesPage()` renders `ProcessesPage`.
- Subdirectories:
  - [[processId]](./[processId]/README.md): `/processes/[processId]`: process editor.
  - [_components](./_components/README.md): Process list and node-graph editor.

## Invariants

- An edited process is standalone: full analysis, but it never counts toward a company loop or readiness.

## Side Effects

- None directly.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
