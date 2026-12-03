# profile_scoring

## Overview

The LLM-assisted boundary of the approved profile-scoring beta. It receives minimized local evidence from interviewiq-api and returns feature assessments and company context; the API owns scoring itself.

## Interface

- `models.py`: `ProfileScoringAssessmentRequest`, `ProfileScoringAssessmentResponse`, `ProfileScoringEvidence`, `ProfileScoringFeature`, `ProfileScoringFeatureAssessment`, `ProfileScoringLLMOutput`, `ProfileScoringUserContext`, versions `PROFILE_ASSESSMENT_ALGORITHM_VERSION`, `PROFILE_ASSESSMENT_PROMPT_VERSION`, `COMPANY_CONTEXT_PROMPT_VERSION`, size caps `MAX_FEATURES`, `MAX_EVIDENCE_ITEMS`, `MAX_TOTAL_INPUT_CHARS`.
- `assess.py`: `run_profile_assessment()`, `build_profile_assessment_prompt()`, `run_company_context()`, `size_mentions()`.
- Served by `POST /profile-scoring/assess` and `POST /profile-scoring/company-context` in `app/api/routes.py`.

## Invariants

- Input is capped (features, evidence items, excerpts, total chars); input over `MAX_TOTAL_INPUT_CHARS` is rejected by request validation.
- This package produces assessments only; it never writes a score into the descriptive profile summary.
- Prompt and algorithm versions are recorded on every response.

## Side Effects

- LLM calls through the routed profile-scoring client; optional web results are bounded by `MAX_WEB_RESULTS`.

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
