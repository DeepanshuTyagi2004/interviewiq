# Reset Password Page

## Overview

Route `/reset-password`: `ResetPasswordPage` shows `ResetPasswordForm` (reads `?token=`) inside `AuthColumn`.

## Interface

- `page.tsx` default export; exports `metadata`.
- Renders components from [`../_components/`](../_components/README.md).

## Invariants

- Pages that read search params wrap the form in `Suspense` (required by `useSearchParams`).
- Metadata sets `referrer: "no-referrer"` so the one-time token does not leak.

## Side Effects

- None in the page itself; the form it renders talks to the auth API.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
