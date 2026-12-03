# lib

## Overview

Non-visual app code: API client, auth, analytics, providers, hooks, utilities and constants.

## Subdirectories & Boundaries

- analytics: [README](./analytics/README.md) - PostHog and redaction.
- api-client: [README](./api-client/README.md) - `apiFetch`; children [endpoints](./api-client/endpoints/README.md) and [generated](./api-client/generated/README.md) (generated from `packages/contracts/openapi.yaml`).
- auth: [README](./auth/README.md) - in-memory token, silent refresh, `AuthProvider`.
- constants: [README](./constants/README.md) - per-module endpoints, keys and shared config.
- hooks: [README](./hooks/README.md) - shared hooks, `useCurrentUser`.
- observability: [README](./observability/README.md) - Sentry placeholder.
- providers: [README](./providers/README.md) - root providers.
- utils: [README](./utils/README.md) - `cn`, formatters, storage, validation.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
