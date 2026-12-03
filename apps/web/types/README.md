# types

## Overview

Hand-written shared types and ambient declarations. API DTO types come from `lib/api-client/generated`, not from here.

## Interface

- `api.ts`: `ApiError` (`code`, `message`, `details?`), `Paginated<T>`.
- `domain.ts`: `UserRole` (`student | admin | recruiter`) and `UserSummary`.
- `env.d.ts`: ambient `NodeJS.ProcessEnv` additions (`NEXT_PUBLIC_API_URL`, PostHog, Sentry, webhook secrets).
- `ui-components.ts`: `WithChildren`, `WithClassName`.

## Invariants

- Known drift: `UserRole` here does not match the API roles (`USER`, `CANDIDATE`, `ADMIN`, see `lib/hooks/useCurrentUser`); `env.d.ts` still declares `NEXTAUTH_URL` and `NEXTAUTH_SECRET` although auth is backend-owned; and despite `apps/web/CLAUDE.md`, `ui-components.ts` holds no `UIComponentType` union.
- Do not hand-write types that mirror API DTOs.

## Side Effects

- None; type-only.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
