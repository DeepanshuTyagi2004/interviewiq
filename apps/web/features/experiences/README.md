# experiences

## Overview

Client for submitting a first-party interview experience; any authenticated user may submit.

## Interface

- `submitExperience(input)` (POST `/api/v1/experiences`), `useSubmitExperience`, type `SubmitExperienceInput` (company, role?, level, content).

## Invariants

- `level` must pass `isEngineeringLevel` or the call rejects with "Choose a valid engineering level". `role` defaults on the backend.

## Side Effects

- One POST per submission; no cache invalidation.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
