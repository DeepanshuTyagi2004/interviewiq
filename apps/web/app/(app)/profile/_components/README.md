# profile/_components

## Overview

Profile page UI: identity, resume details, connected sources and source snapshots.

## Interface

- `ProfileView` (loads `useCandidateProfile`, `useProfile`, `useCurrentUser`; also uses `features/profile-scoring` and `features/onboarding`), `ProfileSkeleton`, `ProfileCard` / `CardEmpty`, `IdentityCard`, `ConnectedSourcesCard`, `ResumeFileRow`, `SourceActivity` (`ActivityCard`), `SourceSignalCards`, `LogoutButton`.
- `identity.ts`: `yearRange`, `externalHref`, `displayLink`.
- Subdirectories:
  - [details](./details/README.md): Editable resume sections on the profile page.

## Invariants

- Descriptive only: source snapshots show stats, never a score or grade. The interview score tile stays "—" until an interview aggregate exists; the provisional profile assessment lives in its own card.
- Level shown uses the single shared engineering-level enum.

## Side Effects

- `LogoutButton` signs out through `useAuth`.
- `ResumeFileRow` replacement runs `useResumeImport` (upload, parse, save).

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
