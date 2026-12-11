# src

## Overview

Entry point and composition root of the API: configuration, dependency wiring, the Express app and process startup. Everything else lives in subdirectories.

## Interface

- `config.ts`: `loadConfig(env)` (zod; throws "Invalid configuration"), `Config`. Required env: `DATABASE_URL`, `MONGODB_URI`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `JWT_SECRET` (32+ bytes), `GITHUB_OAUTH_CLIENT_ID`, `GITHUB_OAUTH_CLIENT_SECRET`, `GITHUB_TOKEN_KEY`, `INTERNAL_API_KEY`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`. Notable optional: `PORT` (8080), `FRONTEND_URL`, `DATABASE_MIGRATE_ON_START` (true), `SCHEDULER_ENABLED` (true), `PROFILE_SCORING_POLICY` (v5), `LIVE_INTERVIEWER_AVAILABLE` (false), `ADMIN_EMAILS`, `AI_SERVICE_KEEPALIVE_MS` (600000; 0 disables the AI-service ping), `BLUEPRINT_*` and `EVALUATION_*` job settings.
- `container.ts`: `createContainer(deps)`; builds repositories, auth, integrations, services and jobs.
- `app.ts`: `createApp(c)`; middleware order is pino-http, security headers, cors (`FRONTEND_URL`, credentials), cookie-parser, `security(jwt)`, JSON body (5 MB), routers, `globalErrorHandler`. Also `GET /api/v1/main/healthcheck` and `/api/v1/main/wake`.
- `index.ts`: `main()`, startup and shutdown.
- Children: [auth](./auth/README.md), [db](./db/README.md), [domain](./domain/README.md), [http](./http/README.md), [integrations](./integrations/README.md), [jobs](./jobs/README.md), [lib](./lib/README.md), [repositories](./repositories/README.md), [routes](./routes/README.md), [services](./services/README.md).

## Invariants

- Config fails fast; the container is the only dependency-injection point and is built once.
- Startup order: config, logger, pg pool and `select 1`, migrations (if enabled), Drizzle, Mongo and indexes, container, app, scheduler registration, listen. Any failure exits 1.
- Schedulers: `profile-scoring` (hourly, if `PROFILE_SCORING_SCHEDULER_ENABLED`); with `SCHEDULER_ENABLED`: live-sweep, blueprint-reconcile, evaluation-reconcile, and weekly github, leetcode and platform refresh, and `ai-keepalive` (pings the AI service `/health` every `AI_SERVICE_KEEPALIVE_MS`, default 10 min, 0 disables).
- Shutdown on SIGTERM or SIGINT stops tasks, closes the server, waits up to 10 s for background work, then closes the pool and Mongo.
- Layering: routes call services, services call repositories, integrations and domain; domain stays pure.

## Side Effects

- On boot: runs Postgres migrations, ensures Mongo indexes, opens connections, starts timers and listens on `PORT`.
- Without an injected mailer, `ConsoleMailer` logs auth links.

## Verification

- Run: `pnpm --filter @interviewiq/api test` (vitest run)
