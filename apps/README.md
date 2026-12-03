# apps

## Overview

The three deployable apps of the InterviewIQ monorepo. Each one builds, tests and deploys on its own; they talk only over HTTP, and the shapes they exchange are defined in `packages/contracts/openapi.yaml`. The browser talks only to `apps/api` and to LiveKit. `apps/api` is the only caller of `apps/ai-service`'s HTTP routes, apart from the voice worker's own calls back to the API.

## Subdirectories & Boundaries

- web: [./web/README.md](./web/README.md) - Next.js 16 frontend (Vercel). Marketing, auth, onboarding, the student app, the live interview room and the TPO admin panel. Presentation only. Uses a Bearer token held in memory plus a refresh cookie, and generates its API types from the OpenAPI contract.
- api: [./api/README.md](./api/README.md) - Node 22 / Express 5 / TypeScript backend (Render). Owns domain logic and persistence (Postgres through Drizzle, MongoDB), backend-owned auth (Google OAuth, email + password, JWT), source collectors (GitHub, LeetCode, coding platforms), interview session orchestration, LiveKit tokens, and server-enforced round gating, cooldowns and readiness. Calls the AI service with `X-Internal-Api-Key`.
- ai-service: [./ai-service/README.md](./ai-service/README.md) - Python FastAPI service (Render) plus the LiveKit voice-interviewer worker (LiveKit Cloud). Owns all LLM work: company research and briefs, resume and LinkedIn PDF parsing, the problem bank, interview blueprints, round packs, the live interviewer, post-interview grading, and profile-scoring assessments. Every route except `/health` requires the internal key.
