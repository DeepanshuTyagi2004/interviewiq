# Signup Page

## Overview

Route `/signup`: `SignupPage` shows `SignUpForm` inside `AuthSplit`; new accounts continue to onboarding.

## Interface

- `page.tsx` default export; exports `metadata`.
- Renders components from [`../_components/`](../_components/README.md).

## Invariants

- Pages that read search params wrap the form in `Suspense` (required by `useSearchParams`).
- Accepts `?email` to prefill.

## Side Effects

- None in the page itself; the form it renders talks to the auth API.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
