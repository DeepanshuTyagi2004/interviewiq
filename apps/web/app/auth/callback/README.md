# OAuth Callback Page

## Overview

Route `/auth/callback`: `AuthCallbackPage` is the landing page after the backend's Google OAuth redirect. The backend has already set the httpOnly refresh cookie; the root `AuthProvider` silently refreshes on mount, and this page waits for `useAuth().status`.

## Interface

- `page.tsx` default export (client; `Suspense` around `AuthCallbackInner` because of `useSearchParams`).
- On `authenticated`: `router.replace(safeNextPath(?next ?? consumeNext()))`. On `unauthenticated`: `router.replace(ROUTES.login + "?error=oauth")`.
- `CallbackSpinner` shows "Signing you in…" with `role="status"`.

## Invariants

- Redirect targets go through `safeNextPath` (same-origin only).
- Shows only a spinner; it never renders tokens.

## Side Effects

- Navigation via `router.replace`; `consumeNext()` reads and clears the stored destination.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
