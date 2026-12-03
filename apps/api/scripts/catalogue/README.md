# scripts/catalogue

## Overview

Static, hand-curated company catalogue data and practice-profile templates consumed by the seed scripts in [..](../README.md).

## Interface

- `types.ts`: `RoundType`, `RoundIn`, `RoleIn`, `QuoteIn`, `CompanyIn`, `rid(scope, key)`.
- `tier1.ts` `TIER1` (google, amazon, microsoft); `tier2.ts` `TIER2` (razorpay, swiggy, cred, zerodha); `tier3.ts` `TIER3` (tcs, infosys, accenture); `tier4.ts` `TIER4` (salescode, byjus, zypp).
- `practiceProfiles.ts`: `PRACTICE_PROFILES` (backend, frontend, fullstack, data-science, ai-ml, devops), `PRACTICE_LEVELS`, `PRACTICE_LEVEL_LABELS`, `PRACTICE_ROLE`, `PRACTICE_NOTICE`, `practiceOverview`, `practiceRoleKey`, `practiceProfiles`, `practiceBrief`.

## Invariants

- Data only. IDs from `rid` are deterministic so re-seeding updates in place.
- Practice templates are labelled simulated ("Simulated practice profile. Not a verified opening or company interview process."), carry typical experience for the level, and never carry pay.

## Side Effects

- None; no database or network access.

## Verification

- Run: `pnpm --filter @interviewiq/api test` (vitest run)
