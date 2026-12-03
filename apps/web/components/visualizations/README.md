# components/visualizations

## Overview

Profile charts and stat tiles for GitHub and LeetCode data. Descriptive only: no scores, ranks or comparisons.

## Interface

- `ContributionHeatmap({ weeks, totalLastYear })` and `heatBin`.
- `GithubStatTiles`, `LeetCodeStatTiles` (+ `prettyLang`).
- `LanguageDistribution`, `LeetCodeDifficulty`, `LeetCodeTopics`, `ShareBar`, `Waveform`.
- `shares.ts`: `SHARE_SLOTS`, `OTHER_COLOR`, `OTHER_PATTERN`, `Share`, `foldShares`, `formatPct`.

## Invariants

- Only `LeetCodeTopics.tsx` is `"use client"`.
- Data types come from `@/features/profile` (`GithubFragment`, `LeetCodeFragment`).
- Heatmap input is weeks of 7 days; bins 0-4 use `--heat-N` tokens.
- `foldShares` keeps the top 5 and folds the rest into "Other"; empty input renders a muted "No ... data yet." line.
- Adding a chart type also needs the `ui_components` registry and synthesis prompt updated (see `apps/web/CLAUDE.md`).

## Side Effects

- None besides local UI state. `Waveform` uses CSS keyframes only.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
