# Marketing Route Group

## Overview

Route group `(marketing)`: the public site. `layout.tsx` (`MarketingLayout`) wraps pages in `MarketingHeader`, `<main>` and `MarketingFooter`. `page.tsx` (`MarketingHomePage`) assembles the landing sections and exports `metadata`.

## Interface

- `/` home page and `layout.tsx`.
- [`_components/`](./_components/README.md), [`about/`](./about/README.md), [`contact/`](./contact/README.md), [`for-colleges/`](./for-colleges/README.md), [`pricing/`](./pricing/README.md).

## Invariants

- Public; no auth gate.
- Home CTAs link through `ROUTES`.

## Side Effects

- None server-side; `LandingMotion` adds client scroll effects.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
