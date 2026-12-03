# Contact Page

## Overview

Route `/contact`: `ContactPage` offers two paths (book a demo, get account help) as `mailto:` links.

## Interface

- `page.tsx` default export; exports `metadata`.
- Reads `NEXT_PUBLIC_CONTACT_EMAIL`.

## Invariants

- If `NEXT_PUBLIC_CONTACT_EMAIL` is unset the page says no mailbox is chosen instead of showing a dead link.

## Side Effects

- Reads one public env var at build time; no network calls.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
