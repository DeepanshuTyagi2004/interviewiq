# Auth Callback Routes (/auth)

## Overview

URL segment `/auth`; holds only the OAuth landing page.

## Subdirectories & Boundaries

- [`callback/`](./callback/README.md): `/auth/callback`.

## Invariants

- No pages of its own.

## Side Effects

- None.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
