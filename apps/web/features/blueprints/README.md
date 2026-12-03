# blueprints

## Overview

Admin diagnostics client for interview-blueprint prep runs: list and inspect runs, rerun, start a bench, version history and diffs, and cached answer keys.

## Interface

- `api.ts` (under `/api/v1/intelligence/blueprints`): `listBlueprintRuns`, `getBlueprintRun`, `rerunBlueprint`, `startBlueprintBench`, `listBenchCandidates`, `listBlueprintVersions`, `diffBlueprintVersions`, `getAnswerKeys`.
- `hooks.ts`: `useBlueprintRuns` (key `["blueprints","runs",filters]`), `useBlueprintRun`, `useBenchCandidates`, `useStartBench`, `useRerunBlueprint`, `useBlueprintVersions`, `useBlueprintDiff`.
- `types.ts`: generated Blueprint and run types plus hand-written `SelectionCandidateRow`, `SelectionSlotTrace`, `InvariantCheck`.

## Invariants

- Payloads are snake_case AI-service JSON.
- Run queries poll every `BLUEPRINT_POLLING.runningIntervalMs` (2500 ms) while any run is running.
- `useBlueprintDiff` is enabled only when both versions are set and differ.

## Side Effects

- Rerun and bench start AI-service prep runs and invalidate `["blueprints","runs"]`.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
