# dashboard/_components

## Overview

Client UI for the home page: greeting, quick tiles, next round, readiness, calendar, week agenda, recent results and researched companies.

## Interface

- `Dashboard` composes `Greeting`, `QuickTiles`, `UpNextCard`, `ReadinessCard`, `CalendarCard`, `WeekAgenda`, `RecentInterviews`, `CompaniesCarousel`.
- Data hooks used: `useCurrentUser`, `useMySessions`, `useLoops`, `useJds`, `useJobCompanies`.
- Pure helpers: `calendar.ts` (`dayKey`, `monthGrid`, `sessionsByDay`, `countInMonth`, `addDays`, `addMonths`, ...) and `sessions.ts` (`upcomingSessions`, `recentSessions`, `weekSessions`, `isFinished`, `sessionPill`, `sessionHref`, `formatSlot`, `outcomeChip`, `scoreText`, ...).

## Invariants

- `ReadinessCard` shows loops still in play, best-progressed first, from `useLoops`; no badge or certificate wording.
- `CompaniesCarousel` lists companies with live researched roles in API order; nothing is ranked.
- `Greeting` shows the render date only (no clock) so an open tab never goes stale; `RoomLink` from `features/interview-live` is used to join a ready round.

## Side Effects

- Read-only: queries only, plus navigation links to interviews, reports and jobs.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
