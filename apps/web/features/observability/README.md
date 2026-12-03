# observability

## Overview

Shared types and a polling hook for admin pipeline consoles (resume parse, interview prep).

## Interface

- `useRunPolling(queryKeyPrefix, runId, fetchRun)`; types `RunSnapshot`, `RunSummary`, `RunStep`, `RunLogEntry`, `RunStatus`, `RunStepStatus`, `RunError`; `isTerminal`.

## Invariants

- Server returns all steps each poll but only log lines after `last_seq`; the hook appends them in a ref reset when `runId` changes.
- Polls every 1000 ms until completed or failed; enabled only with a run id.

## Side Effects

- Repeated GET polling until terminal.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
