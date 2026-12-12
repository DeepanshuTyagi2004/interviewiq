# loops/_components

## Overview

Loop hub, loop detail, schedule and target tabs.

## Interface

- `LoopsHub` (tabs; `useLoops`, `useMySessions`, `useProcesses`, `useTargets`), `LoopsTab`, `LoopCard` (+ `loopNextRounds`; `useSetLoopStatus`), `ScheduleTab`, `TargetsTab`, `LoopDetail` (`useLoop`, `useMySessions`, `useCancelWithToast`, `useSetLoopStatus`, `FlowCanvas`, `SlotDialog`).
- `loopUi.tsx`: `JdTitle`, `LoopStatusPill`, `KindPill`, `loopHref`, `processHref`.

## Invariants

- Each interview slot belongs to one session and no two share a time.
- The active hub tab is `?tab=` (the default tracks tab has no param). Scheduling and joining actions follow `useCurrentUser` access (`canInterview`, `interviewBlocked`).
- `LoopDetail` takes `bookNodeId` (from `?book=`, used by the report's retake and next-round links) and opens that round's booking dialog once, only while the loop is active, the user has interview access and the node's state is `available`. A round in cooldown, locked or already booked just shows the track.
- Only confirmed, unedited processes count as official loops; custom processes live under `/processes`.

## Side Effects

- Mutations: set loop status (`useSetLoopStatus`), cancel sessions (`useCancelWithToast`), confirm loops and toggle targets (`useConfirmLoop`, `useToggleTarget`).

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
