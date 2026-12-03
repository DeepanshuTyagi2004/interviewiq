# interviews/[sessionId]/report route

## Overview

`/interviews/[sessionId]/report`: the post-interview report.

## Interface

- `page.tsx` default `InterviewReportPage({ params })` (async `params`: `sessionId`) renders `ReportView`.
- Subdirectories:
  - [_components](./_components/README.md): Report UI for every state: evaluating, failed, legacy, unscorable, ready.

## Invariants

- The report is shown on this result page only.

## Side Effects

- None directly.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
