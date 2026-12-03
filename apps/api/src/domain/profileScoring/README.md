# domain/profileScoring

## Overview

Deterministic profile-scoring beta: sanitizes stored profile and fragment data, normalizes it into a scoring input, and evaluates it under versioned configs (v1 to v5). Separate from the descriptive profile summary and from interview results. See [../../../docs/profile-scoring-beta.md](../../../docs/profile-scoring-beta.md) and [../../../docs/profile-scoring-v5.md](../../../docs/profile-scoring-v5.md).

## Interface

- `engine.ts`: `evaluateProfile(raw, config = DEFAULT_SCORING_CONFIG, debug?)` (legacy v1 to v4 path; dispatches v5).
- `engineV5.ts`: `evaluateProfileV5`.
- `config.ts`: `LEGACY_V1_SCORING_CONFIG`, `LEGACY_V2_SCORING_CONFIG`, `LEGACY_V3_SCORING_CONFIG`, `DEFAULT_SCORING_CONFIG` (v4), `PROFILE_BETA_V5_SCORING_CONFIG`, `V5_SCORING_CONFIG`, `CURRENT_SCORING_CONFIG` (v5), `SCORING_ENGINE_REVISION` ("r2"), `COMPONENT_LABELS`, `validateScoringConfig`, `linkedInProvider`, `supportsLinkedIn`.
- `adapters.ts`: `sanitizeProfile`, `sanitizeFragmentData`, `normalizeScoringInput`, `buildScoringInput`, `scoringIdentities`, `effectiveDeclaredLevel`, `validTimestamp`; `v5Adapters.ts`: `normalizeV5ScoringInput`.
- Signals: `achievements.ts` (`ACHIEVEMENT_REGISTRY`, `normalizeAchievement`), `competition.ts` (platform adapters, `scoreCompetitionSignals`, `registerCompetitionAdapter`), `competitionResults.ts` (`COMPETITION_KNOWLEDGE_BASE`, `scoreCompetitionResult`), `company.ts` (`scoreCompanyContext`), `experience.ts` (`experienceMonths`, `semanticClaims`), `internship.ts`, `linkedin.ts` (`sanitizeLinkedIn`), `openSource.ts` (`scoreOpenSource`, `qualifyPullRequest`), `readmeTemplates.ts` (`readmeTemplate`).
- LLM assessment inputs: `assessment.ts` (`validateLLMAssessment`, `sanitizeLLMAssessments`), `semantic.ts` (`profileItems`, `semanticItemHash`, `buildItemAssessmentRequest`, `sanitizeSemanticAssessments`, `matchingAssessment`, `INTERNSHIP_TITLE`).
- Helpers: `subFeatures.ts` (`levelWeights`, `composite`, `fillMissing`, `aggregateItems`), `sanitization.ts` (`hashJson`, `deepFreeze`, `cleanText`, ...), `types.ts` (`ScoringInput`, `ScoreEvaluation`, `ScoringConfig`, `ProfileScoreSnapshot`, `ProfileScoreResponse`, `ProfileLeaderboardResponse`, `ProfileDiagnosticsResponse`).

## Invariants

- Eight shared engineering levels; weights must sum to 100 per level and use known component keys (`validateScoringConfig`). v1 snapshots stay replayable on six levels.
- Callers that pass no config get v4 (`DEFAULT_SCORING_CONFIG`); v5 is applied through `CURRENT_SCORING_CONFIG` (see `PROFILE_SCORING_POLICY`).
- v5 has no confidence weighting (every evidence row is confidence 100); missing weighted parts count 0; interchangeable platform signals are alternatives.
- LLM assessments are stored inputs only; evaluation itself is deterministic and every result carries the provisional beta warning.
- Frozen snapshots and booked identities are never rewritten.

## Side Effects

- None; pure scoring and sanitization. Debug sinks only observe.

## Verification

- Run: `pnpm --filter @interviewiq/api test` (vitest run)
