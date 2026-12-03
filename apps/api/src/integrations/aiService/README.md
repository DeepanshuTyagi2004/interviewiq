# integrations/aiService

## Overview

Typed HTTP client for the Python AI service (`apps/ai-service`): briefs, question bank, resume parsing, profile-scoring assessment, blueprint prep, post-interview evaluation and company research.

## Interface

- `client.ts`: `AiServiceClient` (baseUrl, internalApiKey, fetchImpl, log, timeoutMs). Groups: briefs (`fetchBrief`, `listBriefSummaries`, `clearBriefs`), scrape (`triggerScrape`, `stopScrape`, `getScrapeStatus`), questions (`collectQuestions`, `generateQuestionContent`, `questionStats`, `health`, `submitExperience`), resume and LinkedIn (`parseResume`, `startResumeParseRun`, `getResumeParseRun`, `listResumeParseRuns`, `parseLinkedInPdf`), profile scoring (`assessProfileScoring`, `companyContext`), blueprints (`startBlueprintRun`, `getBlueprintRun`, `cancelBlueprintRun`, `getSessionBlueprint`, `listBlueprintRuns`, `startBlueprintBench`, `rerunBlueprint`, `blueprintVersions`, `blueprintDiff`, `blueprintAnswerKeys`), evaluations (`startEvaluationRun`, `getEvaluationRun`, `cancelEvaluationRun`, `getSessionEvaluation`, `listEvaluationRuns`, `rerunEvaluation`), research (`startResearchRun`, `controlResearchRun`, `patchResearchBudget`, `getCompanyDraft`, `decideCompanyDraft`, ...), `purgeUser(candidateId, sessionIds)`.
- `profileAssessment.ts`: zod request/response schemas, version constants (`PROFILE_ASSESSMENT_ALGORITHM_VERSION`, `PROFILE_ASSESSMENT_PROMPT_VERSION`, `COMPANY_CONTEXT_PROMPT_VERSION`), `toStoredLLMAssessments`, parse functions.
- `types.ts`: `BlueprintRunRequest`, `BlueprintRound`, `BlueprintCandidateProfile`, `EvaluationRunRequest`, `EvaluationRunStatus`.

## Invariants

- Every call sends the shared `X-Internal-Api-Key` header (`INTERNAL_API_KEY`); base URL `AI_SERVICE_BASE_URL`, timeout `AI_SERVICE_TIMEOUT_MS` (default 120000). Outbound goes through [../../lib](../../lib/README.md) `http.ts` only.
- Lookup calls (`fetchBrief`, `listBriefSummaries`, `questionStats`, `listQuestions`, `health`, `companyResearchStates`) resolve to null on upstream failure (`fetchBrief` rethrows when `strict`); all other calls throw `UpstreamError`.
- Request and response shapes must match [../../../../../packages/contracts/openapi.yaml](../../../../../packages/contracts/openapi.yaml) and the AI service; prep versions must match across both services.

## Side Effects

- HTTP only to the AI service; no local state. Run, purge and rerun calls are remote writes.

## Verification

- Run: `pnpm --filter @interviewiq/api test` (vitest run)
