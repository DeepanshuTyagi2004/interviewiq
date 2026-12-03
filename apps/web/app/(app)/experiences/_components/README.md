# experiences/_components

## Overview

UI for submitting an interview experience.

## Interface

- `ExperienceForm` (company, level from the shared engineering-level enum, free-text write-up with `MIN_CONTENT`; submits with `useSubmitExperience`).
- `ExperienceGuide`: side panel on what makes a write-up useful and what to leave out.

## Invariants

- Level choices use `lib/constants/engineering-levels`; no free-form level.

## Side Effects

- POSTs to the experiences endpoint via `useSubmitExperience`.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
