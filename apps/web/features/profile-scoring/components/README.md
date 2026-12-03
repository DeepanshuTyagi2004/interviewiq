# profile-scoring/components

## Overview

Presentational pieces of the beta profile-score UI: header readout, score card, recalculate button, explainer page and breakdown and history panel.

## Interface

- `ProfileScoreReadout`, `ProfileScoreCard`, `RecalculateControl({ label?, disabled?, refresh? })`, `ScoreExplainer`, `ScoreBreakdown`, `ScoreHistory`, `snapshotDelta`.

## Invariants

- A missing part shows as "Missing (counts as 0)" or "Waiting for assessment", never negative; a null score shows as an em dash or "Unknown", never 0.
- Rank and percentile show "Unavailable" when percentile is null.
- The leaderboard opt-in switch is disabled while an assessment is in progress or settings are saving.
- `snapshotDelta` returns null when level, algorithm version or config hash differ.
- `ScoreExplainer` copy hard-codes "3 recalculations" (`QUICK_WINS`); the live remaining count comes from the API.

## Side Effects

- The switch PATCHes scoring settings; `RecalculateControl` POSTs and starts a background assessment (disabled at `remaining === 0`).

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
