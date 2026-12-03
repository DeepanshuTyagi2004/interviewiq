# Marketing Shell Components (route-private)

## Overview

Header, footer and nav data for the marketing layout, plus the landing sections in `landing/`.

## Interface

- `MarketingHeader`, `MarketingFooter`, `MobileNav` (client).
- `nav.ts`: `NavLink`, `HEADER_LINKS` (root-relative anchors such as `/#product`), `FOOTER_COLUMNS`.
- [`landing/`](./landing/README.md): home page sections.

## Invariants

- Anchor links are root-relative so they work from every marketing page.
- Route links use `ROUTES`.

## Side Effects

- `MobileNav` holds open/close state only.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
