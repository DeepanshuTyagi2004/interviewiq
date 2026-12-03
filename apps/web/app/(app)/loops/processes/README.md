# loops/processes route

## Overview

Legacy redirect for processes.

## Interface

- `page.tsx` default `OldProcessesPage()` redirects to `ROUTES.processes`.
- Subdirectories:
  - [[processId]](./[processId]/README.md): Legacy redirect for the process editor.

## Invariants

- Processes moved to `/processes`.

## Side Effects

- Redirect only.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
