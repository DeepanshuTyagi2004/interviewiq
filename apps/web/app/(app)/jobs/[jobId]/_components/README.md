# jobs/[jobId]/_components

## Overview

The JD roadmap: suggested process, brief insights and the user's match.

## Interface

- `Roadmap` (tabs; `useJd`, `useJdFit`, `useJobCompanies`, `useBreadcrumbNames`), `RoadmapHeader` / `ReadinessMeter` / `roadmapMeta`, `ProcessTab`, `ProcessFlow`, `RoundCard`, `InsightsTab`, `MatchTab` (+ `partSummary`), `PublishedDetails` (+ `publishedRange`, `hasPublishedDetails`), `RoleActions` (+ `useRoleTrack`).
- `rounds.ts`: `toRoundType`, `isOnlineAssessment`, `bookHref`, `roundNumber`, `roundTitle`, `roundMeta`, `roundTopics`, `roundEvidence`, `isAdminVerifiedProcess`, `topicRows`. `insights.ts`: `groupSources`, `confidenceWord`.

## Invariants

- Rounds are never locked, cleared or scored on this page; `RoadmapHeader` shows an empty "Not started" readiness meter and never a made-up level.
- The suggested process is read-only; a user's own edited processes are standalone and never count toward a loop or readiness.
- Insight counts come only from the brief's source list; unknown endpoints stay unknown, zero is a real value.

## Side Effects

- `RoleActions` mutations: `useConfirmLoop` (start a track), `useCreateProcess` (duplicate), `useToggleTarget` (watch a role); also reads `useJdLoopStatus`, `useOfficialProcess`, `useProcesses`.
- `bookHref` links to `/interviews?jd=<jdId>&round=<roundType>`.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
