# onboarding

## Overview

Data and domain layer for candidate onboarding: resume parse and candidate-profile API, hooks, the react-hook-form and zod schema, DTO-to-form mapping, the resume level guess, education helpers, step memory and highlights text operations.

## Interface

- `api.ts`: `parseResume`, `startResumeParse`, `getResumeParseRun`, `getCandidateProfile`, `saveCandidateProfile` (under `/api/v1/users/me/`).
- `hooks.ts`: `useParseResume`, `useStartResumeParse`, `useResumeParseRun`, `useCandidateProfile`, `useSaveCandidateProfile`.
- `form.ts`: `candidateFormSchema`, `useCandidateForm`, `emptyCandidateForm`, `emptyEducationRow`, `emptyExperienceRow`, `emptyProjectRow`. `mapping.ts`: `responseToForm`, `formToRequest`.
- `education.ts`: `primaryEducation`, `educationLine`. `level-guess.ts`: `guessLevelFromResume`. `step-memory.ts`: `readStep`, `writeStep`, `clearStep`. `highlights-format.ts`: `toggleWrap`, `toggleList`, `shiftIndent`, `continueList`, `isOnListLine`.
- Child: [components](./components/README.md). `index.ts` re-exports the data layer, the wizard and the field components.

## Invariants

- `saveCandidateProfile` rejects locally without a valid engineering level (required when `complete`).
- `formToRequest` drops empty rows and splits skills and achievements; `responseToForm` normalizes legacy levels.
- `guessLevelFromResume` never reads the target role and returns null with too little data.
- `step-memory` ignores bad stored values and fails silently without storage.

## Side Effects

- Saving updates candidate-profile cache and invalidates `PROFILE_QUERY_KEYS.profile`, `SCORE_KEYS.all` and `["auth","me"]`.
- Resume parse sends FormData; `useResumeParseRun` polls until completed or failed. sessionStorage key `iq-onboarding-step`.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
