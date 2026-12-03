# Forgot Password Page

## Overview

Route `/forgot-password`: `ForgotPasswordPage` shows `ForgotPasswordForm` inside `AuthColumn`.

## Interface

- `page.tsx` default export; exports `metadata`.
- Renders components from [`../_components/`](../_components/README.md).

## Invariants

- The form reads no search params, so the page does not need a `Suspense` boundary.

## Side Effects

- None in the page itself; the form it renders talks to the auth API.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
