# app

## Overview

The ai-service Python package: a FastAPI application that holds all LLM logic for InterviewIQ. `main.py` builds the app and its lifespan; the subpackages implement interview-brief generation, the problem bank, company research, interview blueprints, the live interviewer, the post-interview evaluation, resume and LinkedIn parsing, and profile-scoring assessment. interviewiq-api calls it with a shared internal key.

## Local Interface & Invariants

- `main.py`: `app` (title `interviewiq-ai-service`) with routers mounted in this order: core `router`, `linkedin_router`, `admin_router`, `research_router`, `blueprint_router`, `blueprint_admin_router`, `evaluation_router`, `evaluation_admin_router`. `lifespan()` loads settings, attaches the run-log handlers, connects MongoDB, marks interrupted blueprint and evaluation runs failed, builds the Exa client, starts the research runner (when `research_enabled`) and the scheduler (when `SCHEDULER_ENABLED`).
- `config.py`: `Settings` and `get_settings()`; everything comes from the environment. Required: `EXA_API_KEY`, `LLM_API_KEY`, `LLM_MODEL_NAME`, `MONGODB_URL`, `INTERNAL_API_KEY`; all other settings have defaults (provider keys, gates, research, evaluation and interviewer settings).
- `levels.py`: `classify()`, `match_tier()`, `is_on_level()`; seniority classification from verbatim source text (not the user-selected engineering level, which is `app/models/engineering_levels.py`).
- `targets.py`: `Combination`, `fetch_combinations()`; the (company, role, level, specialization) JD targets for briefs, read from interviewiq-api.
- `cli.py`: `python -m app.cli`, runs brief generation once for all combinations and exits. `questions_cli.py`: `python -m app.questions_cli [--force]`, collects the question bank or generates problem content, then exits.
- Missing required settings fail at startup (pydantic `ValidationError`); an unreachable MongoDB stops startup.

## Subdirectories & System Boundaries

- api: [./api/README.md](./api/README.md) - internal-key routers for briefs, questions, resumes, profile scoring, admin ops.
- blueprint: [./blueprint/README.md](./blueprint/README.md) - interview prep pipeline and blueprints.
- db: [./db/README.md](./db/README.md) - Motor connection and repositories for experiences, briefs, questions.
- evaluation: [./evaluation/README.md](./evaluation/README.md) - post-interview report, score and outcome.
- exa: [./exa/README.md](./exa/README.md) - Exa search client.
- gates: [./gates/README.md](./gates/README.md) - Jev decision gates (shadow by default).
- interviewer: [./interviewer/README.md](./interviewer/README.md) - LiveKit voice interviewer worker.
- jobs: [./jobs/README.md](./jobs/README.md) - brief, question-bank jobs, run stores, scheduler.
- linkedin: [./linkedin/README.md](./linkedin/README.md) - stateless LinkedIn PDF extraction.
- llm: [./llm/README.md](./llm/README.md) - LLM clients, routing, structured output, Decisions client.
- models: [./models/README.md](./models/README.md) - shared Pydantic contracts and the engineering-level enum.
- obs: [./obs/README.md](./obs/README.md) - optional Langfuse span.
- profile_scoring: [./profile_scoring/README.md](./profile_scoring/README.md) - LLM-assisted profile feature assessment.
- profile_synthesis: [./profile_synthesis/README.md](./profile_synthesis/README.md) - stub for future profile synthesis.
- prompts: [./prompts/README.md](./prompts/README.md) - versioned brief, enrichment and resume prompts.
- questions: [./questions/README.md](./questions/README.md) - problem bank index, collectors, content.
- research: [./research/README.md](./research/README.md) - company research pipeline.
- resume: [./resume/README.md](./resume/README.md) - resume PDF extraction and parse.
- rounds: [./rounds/README.md](./rounds/README.md) - round packs of interviewer rules.
- templates: [./templates/README.md](./templates/README.md) - generic loop skeletons.

## Global Invariants

- Every route except `GET /health` requires `X-Internal-Api-Key`.
- All LLM calls live here; interviewiq-api holds none.
- Prompts, round packs and speech vocabulary are product IP drafts for owner review; version constants record which wording produced stored data.
- Nothing unverified is stored in the problem bank.
- No scores are written into descriptive profile data; profile scoring and interview evaluation are separate contracts.

## Global Side Effects

- MongoDB (`MONGODB_DB`) holds experiences, briefs, questions, research, blueprint, evaluation and live-interview collections.
- Outbound calls to Exa, Gemini, Groq, Cloudflare Workers AI, Google AI Studio, OpenRouter, GitHub, Kaggle, LiveKit, Deepgram and Sarvam.
- In-process APScheduler job for weekly company research.

## System Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
