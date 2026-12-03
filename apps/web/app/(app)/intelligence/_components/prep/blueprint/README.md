# intelligence/_components/prep/blueprint

## Overview

Read-only viewer for one interview blueprint.

## Interface

- `BlueprintViewer` composes `PersonaCard`, `BriefingCard`, `ArcTimeline`, `PersonalizationCard`, `SlotList`, `SlotDetail`, `BranchTable`, `AnswerKeyView`, `PoliciesCard`, `EvaluationCard`.
- `blueprintToMarkdown`: readable Markdown rendering for review outside the console.

## Invariants

- Read-only. `BriefingCard` shows the briefing exactly as the candidate's session page receives it.
- No scoring formula lives in the blueprint; `EvaluationCard` only lists factors to collect.
- Arc timeboxes should sum to the round duration.

## Side Effects

- None.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
