# report

## Overview

Client for the post-interview round report (grading status, score, questions, disputes) and its presentation helpers.

## Interface

- `api.ts`: `getReport`, `createDispute`. `hooks.ts`: `useReport`, `useCreateDispute`, `isRecheckPending`.
- `presentation.ts`: `formatScore`, `scoreChipText`, `outcomeMeta`, `verdictLabel`, `deltaLabel`, `markerMeta`, `shortLevel`, `mockOutcomeLine`, `roundClock`. `types.ts`: `RoundReport`, `RoundOutcome`, dispute types.

## Invariants

- Copy never says "cleared", "certified" or "badge"; the verdict is the mock interviewer's recommendation.
- Report polls every 5 s while evaluating or re-checking, 30 s when failed.
- `outcomeMeta` falls back to unscorable for unknown outcomes.

## Side Effects

- A dispute POST invalidates the report, session and `["loops"]` queries.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
