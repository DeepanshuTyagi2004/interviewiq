# Login Page

## Overview

Route `/login`: `LoginPage` shows `SignInForm` inside `AuthSplit`.

## Interface

- `page.tsx` default export; exports `metadata`.
- Renders components from [`../_components/`](../_components/README.md).

## Invariants

- Pages that read search params wrap the form in `Suspense` (required by `useSearchParams`).
- Honours `?next`, `?error` and `?email`.

## Side Effects

- None in the page itself; the form it renders talks to the auth API.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
