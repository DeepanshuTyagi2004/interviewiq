# connections/_components

## Overview

Route-private UI for the Connections page; also reused by onboarding's Sources step and the profile page.

## Interface

- `ConnectionsGrid` (stack of rows for every connectable source) and `ConnectionsAside` (live-source count and how sources are used).
- Row components: `ProviderRow` (GitHub-style OAuth), `LeetCodeRow`, `PlatformRow` + `isCodingPlatform` (Codeforces, AtCoder, CodeChef, TUF handles), `LinkedInRow`, `LinkedInReview`, `LinkedInPdfSteps`, `ResumeRow`, `SourceList`.
- Building blocks: `SourceRow` / `SourceTile` (variants `stack`, `divided`), `SourceIcon`, `SyncChip` / `ErrorChip`, `ConnectionButton` (maps a source to its backend authorize endpoint), `DisconnectDialog`.
- Helpers: `useResumeImport` hook (upload, parse, save to candidate profile), `PROVIDERS` / `ProviderMeta`, `sourceDotState` / `SOURCE_DOT_LABEL`, `sourceDate`, `joinDetail`.

## Invariants

- `useResumeImport` is shared by `ResumeRow` and the profile's `ResumeFileRow` so both behave the same: a parsed draft is saved straight to the candidate profile and the user reviews it on Profile.
- A source row's dot state comes from `sourceDotState`; only states where something is running pulse.
- Only GitHub is a live OAuth connection; LeetCode and platforms are handle-based; LinkedIn is a user-uploaded Save-to-PDF import, never scraped.

## Side Effects

- GitHub: browser redirect to the backend authorize endpoint; disconnect via `useDisconnectGithub`.
- Handles: `useConnectLeetCode`, `useDisconnectLeetCode`, `useConnectPlatform`, `useDisconnectPlatform`, `useSourceStatus` (used by `LeetCodeRow`). `LeetCodeRow` and `PlatformRow` poll the shared profile query every few seconds (`PROFILE_POLLING.syncIntervalMs`) while a sync is running.
- Resume and LinkedIn PDF: file upload, async parse (fire and poll), `useSaveCandidateProfile`; LinkedIn goes through `features/linkedin` API and merge preview.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
