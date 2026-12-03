# help/_components

## Overview

FAQ disclosure list.

## Interface

- `FaqList({ items })` and `FaqItem`: several answers can be open at once; collapsed answers are `inert`; height easing respects reduced motion.

## Invariants

- Items are `{ question, answer }` pairs.

## Side Effects

- None (local open state only).

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
