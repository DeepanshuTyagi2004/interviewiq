# db/pg

## Overview

Postgres (Supabase in prod) access: pool and TLS resolution, Drizzle database, schema, and the migration runner.

## Interface

- `client.ts`: `resolvePgConnection(settings)`, `createPgPool(settings, onIdleError?)`, `createDatabase(pool)`, `runMigrations(pool)`, `MIGRATIONS_FOLDER`, types `Database`, `Schema`, `SslMode`, `PgSettings`.
- `schema.ts`: Drizzle tables `users` (app_user), `refreshTokens`, `authTokens`, `companies`, `companyRoleConfigs`, `jobDescriptions`, `companyEnrichments`, `manualJdBriefs`, `githubConnections`, `leetcodeConnections`, `platformConnections`, `interviewSessions`, `interviewProcesses`, `loops`, `targets`; enums `AUTH_TOKEN_PURPOSES`, `COMPANY_STATUSES`, `COMPANY_ORIGINS`, `LOOP_KINDS`, `LOOP_STATUSES`; types `ReviewQuote`, `LiveSummary`, `*Row`.
- `migrate-cli.ts`: entry for `pnpm db:migrate`; reads `DATABASE_URL` (required), `DATABASE_SSL`, `DATABASE_SSL_CA`; pool max 1.

## Invariants

- SSL: `resolvePgConnection` strips sslmode-style URL params; `disable` is no TLS, `require` is TLS without verification, `verify-full` verifies (optional CA). `auto` follows the URL, else `require` for supabase hosts, else off.
- Unique constraints include app_user.email and google_sub, token hashes, companies.slug, (company, role, level), (user, platform) on platform connections.
- `uq_loop_live` is a partial unique index on loops (user_id, jd_id) where status is active or paused.
- Column and table names must stay aligned with the SQL migrations in [../../../drizzle](../../../drizzle); change the schema and generate a migration together.

## Side Effects

- Opens a pg pool; idle errors are logged with console.error and never crash the process.
- Reads a CA file synchronously when configured.
- `runMigrations` applies SQL from `drizzle/` against the database.

## Verification

- Run: `pnpm --filter @interviewiq/api test` (vitest run)
