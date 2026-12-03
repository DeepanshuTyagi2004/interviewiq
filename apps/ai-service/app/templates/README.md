# templates

## Overview

Generic, company-agnostic interview-loop skeletons by (role, level), used when no researched brief exists for a company.

## Interface

- `skeletons.py`: `skeleton_for()`.

## Invariants

- Skeletons are fixed data and never name a company.
- `skeleton_for()` falls back to a default (`_DEFAULT`) for unknown role/level pairs.

## Side Effects

- None.

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
