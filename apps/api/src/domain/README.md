# domain

## Overview

Shared domain vocabulary and pure rules (no I/O): enums, engineering levels, process graphs, preferences, candidate profile DTOs, LinkedIn import schemas, round timing and evaluation rules. Subsystems: [jdFit](./jdFit/README.md) and [profileScoring](./profileScoring/README.md).

## Interface

- `enums.ts`: `ROLES` (USER, CANDIDATE, ADMIN), `SYNC_STATUSES`, `PROFILE_SOURCES`, `CODING_PLATFORMS`, `SESSION_STATUSES`, `ROUND_TYPES` (dsa, system-design, lld, behavioural, hiring-manager), `DEFAULT_ROUND_TYPE`, `roundTypeFromValue`, `optionalRoundType`, `LEVELS`.
- `engineeringLevels.ts`: `ENGINEERING_LEVELS`, `LEVEL_EXPERIENCE_YEARS`, `isEngineeringLevel`, `parseEngineeringLevel`, `normalizeLegacyLevel`, `engineeringLevelView`.
- `evaluation.ts`: `PASS_BASE`, `passMark({level,tier,difficulty})`, `codeStandardFor`, `retakeAfter`, `readinessLevel(passed,total)`.
- `liveRound.ts`: `MOCK_ROUND_MINUTES` (45), `MOCK_ROUND_MIN_MINUTES` (30), `ROUND_MINUTE_CHOICES`, `drawRoundMinutes`, `sessionRoundMinutes`.
- `process.ts`: `processGraphSchema`, `parseProcessGraph`, `roundNodes`, `predecessors`, `nodeStates`, `progressOf`, `linearGraph`, `MAX_ROUND_NODES`, `MAX_INFO_NODES`.
- `preferences.ts`: `PreferencesSchema`, `DEFAULT_PREFERENCES`, `parsePreferencesPatch`, `resolvePreferences`, `toSetPaths`.
- `candidateProfile.ts`: profile DTOs, sanitizers (`str`, `strList`, `safeUrl`, ...), `draftFromParsedResume`.
- `enrichment.ts`: `EnrichmentDocument`, `parseEnrichment`, `enrichmentBrief`, `enrichmentDocumentView`.
- `linkedinImport.ts`: `LINKEDIN_SECTION_KEYS`, `extractionSchema`, `confirmSchema`, `canonicalLinkedInUrl`, `safeLinkedInUrl`, `importedStatus`.
- `practice.ts`: `practiceSnapshot`; `slug.ts`: `slugify`.
- Children: [jdFit](./jdFit/README.md), [profileScoring](./profileScoring/README.md).

## Invariants

- One engineering-level enum everywhere: intern, fresher, sde1, sde2, sde3, staff, principal, distinguished. Legacy aliases normalize on read; unknown labels stay unset.
- Pass mark base: 6.0 (intern, fresher), 6.5 (sde1), 7.0 (sde2), 7.5 (sde3 and up); +0.5 tier 1, +0.25 tier 2, +0.25 hard round; clamped to 5.5-8.5. Cooldown: auto_fail 14 days; below pass 7 days if the gap is under 1.0, else 14; none for passed or unscorable. Readiness comes from rounds passed. These are provisional owner-reviewed constants.
- A mock round is 30, 35, 40 or 45 minutes; sessions with no stored length read as 45.
- A process graph has at most 12 round nodes and 12 info nodes.

## Side Effects

- None; pure functions and schemas.

## Verification

- Run: `pnpm --filter @interviewiq/api test` (vitest run)
