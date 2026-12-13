# loops

## Overview

Data and domain layer for loops, the per-JD interview tracks built from a process graph: API calls, TanStack Query hooks, graph validation mirroring the server, the preset catalogue, slot maths, readiness copy and booking error mapping. Heavy UI is deep-imported from `components/`.

## Interface

- `api.ts`: `listLoops`, `getLoop`, `confirmLoop`, `setLoopStatus`, `listProcesses`, `getProcess`, `createProcess`, `updateProcess`, `duplicateProcess`, `deleteProcess`, `getOfficialProcess`, `listTargets`, `addTarget`, `removeTarget`, `getJdLoopStatus` (under `/api/v1/loops`, `/processes`, `/targets`).
- `hooks.ts`: `useLoops`, `useLoop`, `useProcesses`, `useProcess`, `useOfficialProcess`, `useTargets`, `useJdLoopStatus`, `useConfirmLoop`, `useSetLoopStatus`, `useCreateProcess`, `useUpdateProcess`, `useDuplicateProcess`, `useDeleteProcess`, `useToggleTarget`. Keys from `LOOP_QUERY_KEYS`.
- `graph.ts`: `graphProblems`, `wouldCreateCycle`, `newRoundNode`, `newPresetNode`, `newCatalogueNode`, `newInfoNode`, `roundTypeLabel`, limits `MAX_ROUND_NODES`/`MAX_INFO_NODES` (12).
- `presets.ts`: `NODE_CATEGORIES`, `NODE_PRESETS`, `ROUND_PRESETS`, `filterNodePresets`, `presetFormatLine`. `slots.ts`: `SLOT_HOURS` (`FIRST_SLOT_HOUR` 7 to `LAST_SLOT_HOUR` 23), `isSlotTaken`, `holdsSlot`, `slotAt`. `readiness.ts`: `readinessLine`, `readinessSummary`, `trackStatus`. `errors.ts`: `bookingError`, `limitError`. `types.ts`: OpenAPI aliases and `isRoundNode`.
- Child: [components](./components/README.md).

## Invariants

- `createProcess` and `updateProcess` reject locally unless the level passes `isEngineeringLevel`.
- `graphProblems`: at least one round, at most 12 rounds and 12 info nodes, every round named, no cycles, all rounds connected.
- Round presets store `MOCK_ROUND_MINUTES` (45); the real length is drawn at booking. Info presets are not runnable.
- `presetFormatLine` says which interviewer format a preset runs as ("Runs as a coding (DSA) interview"), from its round type. It is null for reference steps and for the machine coding preset, which has its own format in the interviewer.
- `SLOT_HOURS` is the one list of bookable hours for both booking screens: every hour from 07:00 to 23:00, local time. It is a picker choice; the API has no hour rule, so "Start now" works at any hour.
- `limitError` gives the web wording for the API's usage refusals (`round_cooldown`, `open_bookings_limit`, `trial_rounds_used`, `live_rounds_limit`, `rate_limited`), taking only the date or time from the API's message; `bookingError` falls through to it.
- `readinessSummary` counts only loops that count toward readiness (not practice templates, not abandoned). Copy never says "cleared" and frames readiness as a mock process.
- Every mutation invalidates `["loops"]` and interview sessions.

## Side Effects

- HTTP through `apiFetch`; cache writes via `setQueryData` on process update.
- `graph.ts` uses `Math.random` for node ids.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
