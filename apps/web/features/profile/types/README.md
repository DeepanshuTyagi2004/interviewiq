# profile/types

## Overview

Hand-written types mirroring `GET /api/v1/profile/me` and the source fragment shapes.

## Interface

- `ProfileResponse`, `ProfileUser`, `ProfileSource`, `SourceKind`, `CodingPlatformKind`, `SyncStatus`, `NotableItem`, `SkillItem`, `ProfileFragments`, `GithubFragment`, `LeetCodeFragment`, `CodingPlatformFragment`, `ProvenanceItem` and their parts.

## Invariants

- No score, rank, grade or comparative field: this is the descriptive contract.
- `LeetCodeFragment.streak` is always null; `SkillItem.evidence` is not a score and is not rendered.
- The backend sends empty strings, not null, for absent GitHub name and primary language.

## Side Effects

- None; only runtime import is `PROFILE_SYNC_STATUS`.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
