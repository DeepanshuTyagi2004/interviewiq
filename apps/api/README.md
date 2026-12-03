# @interviewiq/api Blueprint

## System Overview

InterviewIQ backend: Node.js 22+, Express 5, TypeScript (ESM). Postgres (Supabase) via Drizzle holds the relational core; MongoDB (Atlas) holds documents. It owns authentication (Google OAuth or email and password, custom JWT), sources and profile data, JD fit and profile scoring, loops and processes, interview sessions, live-round entry via LiveKit, and round gating; all LLM logic is delegated to the AI service over HTTP. Conventions are in [CLAUDE.md](./CLAUDE.md) and [AGENTS.md](./AGENTS.md); deeper notes are in [docs](./docs).

## Local Interface & Invariants

- `package.json` scripts: `dev`, `build`, `start`, `typecheck`, `test`, `test:watch`, `db:generate`, `db:migrate`, `migrate:documents`.
- `Dockerfile`: two-stage build from the repo root (`docker build -f apps/api/Dockerfile .`), runs `node dist/index.js` as user `node` on port 8080. `drizzle.config.ts` reads `DATABASE_URL`.
- `tsconfig.build.json` excludes tests; `vitest.config.ts` runs `test/**/*.test.ts` with PGlite and mongodb-memory-server.

## Subdirectories & System Boundaries

- src: [./src/README.md](./src/README.md) - app, config, container, startup; holds auth, db, domain, http, integrations, jobs, lib, repositories, routes, services.
- drizzle: [./drizzle/README.md](./drizzle/README.md) - Postgres migrations applied at startup.
- scripts: [./scripts/README.md](./scripts/README.md) - seeding, migration and dev tooling (catalogue data and dev persona tools beneath).

## Global Invariants

- HTTP contract is defined by `packages/contracts/openapi.yaml`; routes stay thin and services enforce gating, cooldowns and role checks.
- Only an unedited, suggested loop counts toward readiness; no readiness badges or company endorsement wording.
- The descriptive profile summary carries no scores; profile scoring and JD fit are separate contracts.
- One engineering-level enum everywhere; secrets (GitHub tokens) are encrypted at rest.

## Global Side Effects

- Postgres and MongoDB reads and writes, startup migrations and index creation, background schedulers, outbound HTTP to the AI service, GitHub, LeetCode, coding platforms and Google, LiveKit room and token calls, and console-logged auth links until a mailer exists.

## System Verification

- Run: `pnpm --filter @interviewiq/api test` (vitest run)
