# Auth Route Group

## Overview

Route group `(auth)` for sign-in, sign-up and password flows. `layout.tsx` (`AuthLayout`) is a full-viewport shell: header (`Logo`, `ThemeToggle`, back-to-site link) over a floating glass card; the page never scrolls, the card does.

## Interface

- `layout.tsx`: default export `AuthLayout`.
- [`_components/`](./_components/README.md): forms and helpers.
- [`login/`](./login/README.md), [`signup/`](./signup/README.md), [`forgot-password/`](./forgot-password/README.md), [`reset-password/`](./reset-password/README.md), [`verify-email/`](./verify-email/README.md).

## Invariants

- Layout is a Server Component; no auth gate (these pages are public).
- Links use `ROUTES` from `@/lib/constants/shared`.

## Side Effects

- None in the layout.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
