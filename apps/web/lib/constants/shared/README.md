# constants/shared

## Overview

App-global constants behind one barrel: `import { ROUTES } from "@/lib/constants/shared";`.

## Interface

- `config.ts`: `APP_CONFIG` (`name`, `description`, `apiUrl`, `posthogKey`).
- `endpoints.ts`: `AUTH_ENDPOINTS` (refresh, logout, register, login, verifyEmail, resendVerification, forgotPassword, resetPassword under `/api/v1/auth/`) and `USER_ENDPOINTS` (me, preferences, sessionsRevoke, export under `/api/v1/users/me`).
- `routes.ts`: `ROUTES`, the path map for marketing, auth, app and admin pages, with nested `settings` and `admin` objects.
- `index.ts`: `export *` of the three files.

## Invariants

- All objects are `as const`.
- Auth is backend-owned; there are no NextAuth routes in `ROUTES`.

## Side Effects

- `APP_CONFIG` reads `process.env.NEXT_PUBLIC_API_URL` and `NEXT_PUBLIC_POSTHOG_KEY` at module load; both fall back to `""`.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
