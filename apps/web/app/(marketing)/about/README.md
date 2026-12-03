# About Page

## Overview

Route `/about`: `AboutPage` states why InterviewIQ exists and four principles (real process, interviewer who read your resume, evidence on every claim, readiness not badges).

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
