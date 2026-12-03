# profile/_components/details

## Overview

Editable resume sections on the profile page.

## Interface

- `DetailsProvider` / `useDetails` / `SectionKey` / `SECTION_LABEL`: one form (`useCandidateForm`) over the candidate profile, saved per section with `useSaveCandidateProfile`.
- `EditableSection`: read-only view plus edit mode.
- `sections.tsx`: `ContactSection`, `EducationSection`, `SkillsSection`, `AchievementsSection`, `ExperienceSection`, `ProjectsSection`.

## Invariants

- Saving a section validates only the fields that section owns.
- Edit mode reuses the onboarding field components; content is descriptive and shows what the resume says.

## Side Effects

- Saving writes the candidate profile through the API.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
