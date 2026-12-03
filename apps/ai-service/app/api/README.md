# api

## Overview

FastAPI routers for the ingestion, brief, question-bank, resume, profile-scoring and admin endpoints. All routes except `GET /health` require the shared `X-Internal-Api-Key` header; they are called by interviewiq-api, never by a browser.

## Interface

- `deps.py`: `require_internal_key()`, `get_exa()`.
- `routes.py` (`router`): `GET /health`, `GET /briefs`, `GET /briefs/{company}/{role}/{level}/{specialization}`, `POST .../refresh`, `GET /questions/stats`, `GET /questions`, `GET /experiences/{company}/{role}/{level}`, `POST /resumes/parse`, `POST /profile-scoring/assess`, `POST /profile-scoring/company-context`, `POST /users/purge`.
- `admin.py` (`router`, prefix `/admin`): `POST /admin/experiences`, `POST /admin/scrape/run`, `POST /admin/scrape/stop`, `GET /admin/scrape/status`, `POST /admin/questions/collect`, `POST /admin/questions/generate`, `POST /admin/briefs/clear`, `POST /admin/resume/parse/run`, `GET /admin/resume/parse/runs`, `GET /admin/resume/parse/runs/{run_id}`.

## Invariants

- The key check is a FastAPI dependency (declared per route in `routes.py`, per router elsewhere); a route without it is a bug.
- Resume uploads are capped (`_MAX_RESUME_BYTES`).
- Routes stay thin: work happens in `app/jobs`, `app/db`, `app/resume` and `app/profile_scoring`.

## Side Effects

- Reads and writes MongoDB through `app/db`; starts background runs via `app/jobs`; calls the LLM for resume parsing and profile-scoring assessment; `POST /users/purge` deletes a user's stored data.

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
