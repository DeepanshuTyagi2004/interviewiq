# components/observability

## Overview

Admin run-console UI: timelines, log terminal and hairline tables for background runs (research, resume parse, blueprints).

## Interface

- `ConsoleCard`, `HeaderCount`, `LookPill`, `CardEmpty`; `HairlineTable`, `HairlineHead`, `Th`, `Tr`, `Td`.
- `LogTerminal` and `LogLine`, `levelClass`; `RunLogStream`; `RunTimeline`; `RunConsole`.
- `status.ts`: `PillLook`, `OUTLINE_PILL`, `DASHED_PILL`, `GHOST_PILL`, `STEP_PILL`, `STEP_DOT`, `runDotState`, `prettyStepName`, `formatDuration`.

## Invariants

- `LogTerminal`, `RunLogStream`, `RunTimeline`, `RunConsole` are `"use client"`; `ConsoleCard`, `HairlineTable`, `status.ts` are server-safe.
- Run data types (`RunSnapshot`, `RunStep`, `RunLogEntry`) come from `@/features/observability`.
- Log rows are keyed by `seq`.

## Side Effects

- `LogTerminal` auto-scrolls to the bottom when new logs arrive, only while the reader is following (24 px threshold).
- No network calls or timers.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
