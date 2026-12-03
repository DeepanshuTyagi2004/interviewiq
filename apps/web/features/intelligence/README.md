# intelligence

## Overview

Admin console client for the brief-generation and question-bank pipeline, admin user roles and the profile-scoring live trace.

## Interface

- `api.ts`: `triggerScrape`, `triggerCollect`, `stopScrape`, `getScrapeStatus`, `listBriefs`, `clearBriefs`, `getBrief`, `listUsers`, `updateUserRole`, `listQuestions`, `listProblemBank`, `getQuestionBankStats`, `triggerQuestionGeneration`.
- `hooks.ts`: `useScrapeStatus` (polls 1500 ms), `useTriggerScrape`, `useTriggerCollect`, `useStopScrape`, `useClearBriefs`, `useBriefs`, `useBrief`, `useUsers`, `useUpdateUserRole`, `useQuestions`, `useProblemBank`, `useQuestionBankStats`, `useTriggerQuestionGeneration`.
- `live-profile.ts`: `LIVE_PROFILE_ENDPOINT`, `streamLiveProfileCalculation` (NDJSON), `buildLiveTraceReport`. `types.ts`: briefs, questions, scrape status types.

## Invariants

- `getBrief` URL-encodes each path segment; `questionQuery` defaults limit to 100.
- The NDJSON stream is flushed at EOF; an unparseable line becomes a synthetic error event (seq -1).
- `Question.round_type` omits "hiring-manager" while `RoundType` includes it; check before using it for such questions.

## Side Effects

- Trigger and stop start or halt admin runs; `clearBriefs` deletes all briefs; `updateUserRole` changes a role; the live trace POST runs a profile-scoring calculation.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
