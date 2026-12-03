# profile/score route

## Overview

`/profile/score`: explains how the profile score works.

## Interface

- `page.tsx` exports `metadata` (title "How your profile score works · InterviewIQ") and `ProfileScorePage()` rendering `ScoreExplainer` from `features/profile-scoring`.

## Invariants

- Explanatory only; the score is a provisional beta, never presented as a validated hiring assessment.

## Side Effects

- None.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
