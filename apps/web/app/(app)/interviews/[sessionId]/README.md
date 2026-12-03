# interviews/[sessionId] route

## Overview

`/interviews/[sessionId]`: one session and its next step.

## Interface

- `page.tsx` default `InterviewSessionPage({ params })` (async `params`: `sessionId`) renders `SessionDetail`.
- Subdirectories:
  - [_components](./_components/README.md): Session detail UI: status, prep progress, briefing and the single next action.
  - [live](./live/README.md): `/interviews/[sessionId]/live`: the live interview room.
  - [report](./report/README.md): `/interviews/[sessionId]/report`: the post-interview report.

## Invariants

- The candidate sees progress steps and a briefing only, never topics, problems or difficulty.

## Side Effects

- None directly.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
