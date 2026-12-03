# intelligence/_components/prep

## Overview

Interview prep diagnostics tab: runs, stage traces, blueprint, version diffs and benchmarks.

## Interface

- `PrepTab` (`?bpr=`), `RunList` (`useBlueprintRuns`, `useDebounced`), `RunFilters`, `RunRow`, `RunDetail` (`useBlueprintRun`), `RunHeader` (`useRerunBlueprint`), `StageTimeline` (+ `orderedStages`), `VersionsDiff` (`useBlueprintVersions`, `useBlueprintDiff`), `BenchDialog` (`useBenchCandidates`, `useStartBench`).
- `ui.tsx` (`Section`, `Lines`, `Facts`, `CopyButton`, `MonoBlock`, `Collapsible`, `ErrorBox`, `PassMark`), `format.ts` (`formatMs`, `callTotals`, `downloadText`, ...), `vocabulary.ts` (round types, stage labels, condition families), `fixtures.ts` (fixture data for tests).
- Subdirectories:
  - [blueprint](./blueprint/README.md): Read-only viewer for one interview blueprint.
  - [stages](./stages/README.md): Per-stage trace views for a prep run.

## Invariants

- Typed filters settle through `useDebounced` before refetching; selects apply at once.
- Vocabularies are UI labels over values the API already sends, not DTOs.
- The selected run lives in the URL: `PrepTab` reads `?bpr=` and writes it (with `tab=prep`) through `router.replace`; `RunDetail` is keyed by run so an open stage drawer never carries over.

## Side Effects

- `useBlueprintRuns` and `useBlueprintRun` poll while a run is `running`; a re-run selects the new run on success.
- Admin mutations: re-run a blueprint, start a bench run; `downloadText` saves a file in the browser.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
