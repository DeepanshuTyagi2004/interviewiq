# profile-scoring

## Overview

Client for the beta profile score, same-level leaderboard and diagnostics, with the explainer copy. Separate from the descriptive profile and from interview scores.

## Interface

- `api.ts`: `getProfileScore`, `recalculateProfileScore`, `updateScoringSettings`, `getProfileLeaderboard(level)`, `getProfileDiagnostics(userId?)`.
- `hooks.ts`: `useProfileScore`, `useScoringSettings`, `useRecalculateProfileScore`, `useProfileLeaderboard`, `useProfileDiagnostics`. `constants.ts`: `SCORE_KEYS`, `scoreValue`, `percent`, `BETA_NOTE`, `LEVEL_OPTIONS`.
- `explainer.ts`: `PART_GUIDE`, `LEVEL_WEIGHTS`, `WEIGHT_COLUMNS`, `HOW_STEPS`, `RULES`, `NOT_THIS`, `QUICK_WINS`. `types.ts`: schema aliases. `test-fixtures.tsx`: `scoringWrapper` and fixtures.
- `index.ts` exports types, constants, hooks, `ProfileScoreCard`, `ProfileScoreReadout`, `ScoreExplainer`. Child: [components](./components/README.md).

## Invariants

- `LEVEL_WEIGHTS` rows sum to 100 and hand-copy the backend table; keep in sync with `apps/api/docs/profile-scoring-v5.md`.
- Recalculation is explicit; a source read never triggers a scoring mutation.
- Leaderboards rank same-level peers only and are opt-in.
- `useProfileScore` polls every 4 s while an assessment is in progress; diagnostics poll every 3 s while running.

## Side Effects

- A QueryCache subscription in `useProfileScore` invalidates `SCORE_KEYS.all` when profile sources or provenance change.
- Mutations write `SCORE_KEYS.me`. Depends on `features/profile` (`ProfileResponse`).

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
