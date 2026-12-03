# (app) route group

## Overview

The signed-in student app: the layout that wraps every route below it, plus one folder per area.

## Interface

- `layout.tsx` default export `AppLayout({ children })`: wraps children in `RequireAuth`, mounts `VisionPrefetch`, renders `AppShell` around `OnboardingGate`.
- Routes served from this group: `/dashboard`, `/connections`, `/profile` (+ `/profile/score`), `/jobs`, `/loops`, `/processes`, `/interviews`, `/leaderboard`, `/experiences`, `/practice`, `/settings`, `/help`, `/intelligence`.
- Subdirectories:
  - [connections](./connections/README.md): `/connections`: the page where a user connects optional sources (GitHub, LeetCode, coding platforms, LinkedIn PDF, resume).
  - [dashboard](./dashboard/README.md): `/dashboard`: the signed-in home.
  - [experiences](./experiences/README.md): `/experiences`: form for sharing a real interview experience.
  - [help](./help/README.md): `/help`: FAQs and keyboard shortcuts.
  - [intelligence](./intelligence/README.md): `/intelligence`: the admin console, tabbed.
  - [interviews](./interviews/README.md): `/interviews`: mock interviews hub with booking form and the user's sessions.
  - [jobs](./jobs/README.md): `/jobs`: the company library, with sub-routes for a company's roles and a single JD roadmap.
  - [leaderboard](./leaderboard/README.md): `/leaderboard`: the profile leaderboard (beta).
  - [loops](./loops/README.md): `/loops` ("My tracks"): subscribed tracks, schedule and targets; plus per-loop detail and legacy redirects.
  - [practice](./practice/README.md): `/practice`: placeholder.
  - [processes](./processes/README.md): `/processes`: custom interview processes and their editor.
  - [profile](./profile/README.md): `/profile` (the user's profile) and its sub-routes.
  - [settings](./settings/README.md): Settings area: shared layout with a sub-nav; each section is its own route.

## Invariants

- Every route here is signed-in only (`RequireAuth`); users who have not finished onboarding are redirected to `/onboarding` by `OnboardingGate`. Onboarding itself lives in a different route group.
- Pages are Server Components by default; `params` and `searchParams` are Promises and are awaited. Interactive UI sits in route-private `_components/` folders with `"use client"`.
- Types for API data come from the generated OpenAPI client via `@/features/*`; nothing in this tree hand-writes API DTOs.
- Product rules shown here: readiness is never a badge or implied company endorsement; an edited process is standalone and never counts toward a loop or readiness; JD match is fit only, never eligibility.

## Side Effects

- `VisionPrefetch` downloads the live room's camera-check files in the background once per device.
- Child routes call the API through feature hooks (TanStack Query), and redirect with `next/navigation`.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
