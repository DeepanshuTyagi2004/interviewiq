# For Colleges Page

## Overview

Route `/for-colleges`: `ForCollegesPage` pitches the TPO pilot with three steps and the `Universities` section.

## Interface

- `page.tsx` default export; exports `metadata` (title and description).
- Uses `CONTAINER` and `OutlineLink` from [`../_components/landing/`](../_components/landing/README.md) primitives.

## Invariants

- Server Component with static copy.
- Copy keeps the no-badge, no-endorsement framing.

## Side Effects

- None.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
