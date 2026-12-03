# features

## Overview

Cross-route feature logic for the Next.js web app: API clients, TanStack Query hooks, types and shared components, one directory per feature. Types come from the OpenAPI contract in `packages/contracts`. Barrels (`index.ts`) are the public surface; some UI is deep-imported.

## Subdirectories & Boundaries

- account: [./account/README.md](./account/README.md) preferences, export, deletion
- admin: [./admin/README.md](./admin/README.md) empty placeholder
- admin-validation-controls: [./admin-validation-controls/README.md](./admin-validation-controls/README.md) admin validation switches
- billing: [./billing/README.md](./billing/README.md) empty placeholder
- blueprints: [./blueprints/README.md](./blueprints/README.md) blueprint prep diagnostics
- evaluations-admin: [./evaluations-admin/README.md](./evaluations-admin/README.md) grading run diagnostics
- experiences: [./experiences/README.md](./experiences/README.md) submit interview experiences
- intelligence: [./intelligence/README.md](./intelligence/README.md) briefs, question bank, live profile trace
- interview: [./interview/README.md](./interview/README.md) session booking and live join
- interview-live: [./interview-live/README.md](./interview-live/README.md) live room (LiveKit, proctoring, workspace)
- jobs: [./jobs/README.md](./jobs/README.md) JD library and JD fit
- linkedin: [./linkedin/README.md](./linkedin/README.md) LinkedIn PDF import
- loops: [./loops/README.md](./loops/README.md) per-JD loops and process graphs
- observability: [./observability/README.md](./observability/README.md) run polling hook
- onboarding: [./onboarding/README.md](./onboarding/README.md) resume parse and profile form
- profile: [./profile/README.md](./profile/README.md) descriptive profile and sources
- profile-scoring: [./profile-scoring/README.md](./profile-scoring/README.md) beta profile score
- report: [./report/README.md](./report/README.md) post-interview report
- research: [./research/README.md](./research/README.md) company research admin
- resume-bench: [./resume-bench/README.md](./resume-bench/README.md) resume parse bench

## Global Invariants

- Auth is backend-owned; calls go through `apiFetch`, and some pass `retryAuth: false`.
- Profile summary stays descriptive; scores live in separate contracts (profile-scoring, report).
- Readiness copy never implies a badge or company endorsement.
- Engineering levels are validated with `isEngineeringLevel` before writes.

## Global Side Effects

- HTTP to the API; TanStack Query cache writes and invalidation; polling for in-progress runs; browser APIs in `interview-live`.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
