# jobs

## Overview

Client for the JD library: catalogue list, JD detail, companies and the user's JD-fit score.

## Interface

- `api.ts`: `listJds`, `getJd`, `listJobCompanies`, `listJdFit`, `getJdFit`.
- `hooks.ts`: `useJds`, `useJd`, `useJobCompanies`, `useJdFitList`, `useJdFit`, `shouldRetryJd`. `types.ts`: `JdSummary`, `JdDetail`, `ConsolidatedRound`, `InterviewProcess`, `JobCompany`, `DataAvailability`, fit types.

## Invariants

- For practice templates, `honestTemplate` forces null confidence, availability "none" and null CTC.
- Fit queries use staleTime 0 and recompute live; fit is not eligibility and is separate from other scores.
- `interviewProcess` is snake_case from the AI service; other JD fields are camelCase. `kind: "info"` rounds are never booked.
- `shouldRetryJd` does not retry 4xx errors.

## Side Effects

- Reads only.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
