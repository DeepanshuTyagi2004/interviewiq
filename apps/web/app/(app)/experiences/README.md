# experiences route

## Overview

`/experiences`: form for sharing a real interview experience.

## Interface

- `page.tsx` default `ShareExperiencePage()` renders `PageHeader`, `ExperienceForm` and `ExperienceGuide`.
- Subdirectories:
  - [_components](./_components/README.md): UI for submitting an interview experience.

## Invariants

- Server Component shell only.

## Side Effects

- None directly.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
