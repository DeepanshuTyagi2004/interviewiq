# intelligence/_components/prep/stages

## Overview

Per-stage trace views for a prep run.

## Interface

- `StageDrawer` (right-side drawer), `ContextStage` (`useBlueprintVersions`, `usePreviousParts`), `SelectionStage`, `AnswerKeysStage`, `ValidateStage` (invariant checks from the untyped `detail.checks`), `LlmCallList` (LLM and sandbox calls: attempt, model, latency, tokens, validity).

## Invariants

- Read-only diagnostic views; prompts and raw replies are shown on demand.

## Side Effects

- None.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
