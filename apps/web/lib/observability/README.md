# lib/observability

## Overview

Placeholder for Sentry setup.

## Interface

- `SENTRY_DSN`, read from `NEXT_PUBLIC_SENTRY_DSN` (default `""`).

## Invariants

- Sentry is not initialised here; a TODO says init belongs in `instrumentation.ts`. Any future setup must redact secrets in URLs, as `lib/analytics` does.

## Side Effects

- Reads one env var at module load. No network or SDK init.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
