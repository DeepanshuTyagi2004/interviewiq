# onboarding/components

## Overview

The three-step onboarding wizard (Resume, Profile, Sources) with a live profile preview, plus shared form fields reused by the profile edit page.

## Interface

- `OnboardingWizard`, `OnboardingSteps`, `ResumeUpload`, `ParsedSummary`, `ProfilePreview`.
- Fields: `PersonalFields`, `EducationExperienceFields`, `EducationFields`, `ExperienceFields`, `ProjectFields`, `SkillsField`, `AchievementsField`, `HighlightsEditor`, `SkillsInput` (and `parseSkills`).

## Invariants

- Step defaults to Profile when a saved profile exists, else Resume; the step is kept per tab.
- Leaving Profile validates name, email and level, then saves a draft (`complete: false`); finish sends `complete: true` and needs a valid level.
- `ResumeUpload` accepts PDF only, up to `RESUME_MAX_BYTES`, starts an async parse and follows it through `useResumeParseRun` (which polls every `RESUME_PARSE_POLL_MS`), and fires `onParsed` once per run.
- Level is preselected from the resume only if nothing was chosen or the choice is still the earlier guess.

## Side Effects

- Uses the onboarding hooks (resume parse, save profile), toasts, sessionStorage step memory and a router redirect to the dashboard on finish; optimistic update of `["auth","me"]`.
- Imports `ConnectionsGrid` from `app/(app)/connections/_components`.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
