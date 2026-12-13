# routes

## Overview

Express routers, one factory per area, each `export function <name>Router(c: Container)`. Handlers are thin: they call services and map domain errors to HTTP. Mounted in [../app.ts](../app.ts). Auth rules come from [../http](../http/README.md).

## Interface

- `auth.ts` `authRouter` (root paths): Google OAuth start and callback, `/api/v1/auth/{refresh,logout,register,login,verify-email,resend-verification,forgot-password,reset-password}`; `clearRefreshTokenCookie`.
- `users.ts`: `usersRouter` (`/api/v1/users`, GET /me), `candidateProfileRouter` (`/api/v1/users/me`: resume parse, parse runs, candidate-profile GET/PUT).
- `account.ts` `accountRouter` (`/api/v1/users/me`): preferences, rename, session revoke, export, delete.
- `linkedin.ts` `linkedinRouter` (`/api/v1/users/me/linkedin`): status, PDF import, confirm, disconnect.
- `connections.ts`: `githubConnectionRouter`, `leetcodeConnectionRouter`, `platformConnectionsRouter` under `/api/v1/connections`.
- `profileScoring.ts` `profileScoringRouter`: `/api/v1/users/me/profile-score` (GET, POST, PATCH settings), `/api/v1/profile-leaderboard`, admin `/api/v1/intelligence/diagnostics` and `/profile-scoring/live`.
- `jdFit.ts` `jdFitRouter` (`/api/v1/jd-fit`); `catalogue.ts`: `companiesRouter`, `jdsRouter`, `experiencesRouter`, `aiServiceUnreachable`.
- `loops.ts`: `loopsRouter` (`/api/v1/loops`), `processesRouter` (`/api/v1/processes`), `targetsRouter` (`/api/v1/targets`).
- `interviews.ts` `interviewsRouter` (`/api/v1/interviews`): sessions (create, list, get, reschedule, cancel, prep retry), live (start, get, warm, end, readiness), report and disputes.
- `intelligence.ts` (admin): `intelligenceRouter`, `blueprintAdminRouter`, `evaluationAdminRouter`, `resumeBenchRouter` under `/api/v1/intelligence`.
- `admin.ts`: `adminCompaniesRouter` (`/api/v1/admin/companies`), `adminUsersRouter` (`/api/v1/admin/users`); `research.ts` `adminResearchRouter` (`/api/v1/admin/research`); `validationControls.ts` `adminValidationControlsRouter`.
- `internal.ts` `internalRouter` (`/api/v1/internal`, key-protected): scrape targets, brief problems, research targets, live session context and end (used by the AI service and live worker).

## Invariants

- `/api/v1/intelligence/**` and `/api/v1/admin/**` are ADMIN only; `/api/v1/internal` needs `x-internal-api-key`; everything else needs a Bearer token except the public auth paths.
- Role gating for interviews (CANDIDATE or ADMIN, or a USER on the self-serve trial) and the usage caps are enforced in services (`InterviewAccess`), not here; cancel, list, get and report are Bearer only.
- `interviews.ts` applies the per-user rate limits (429 `rate_limited` + `Retry-After`) to booking, reschedule, prep retry, warm and go-live. Readiness never answers with an error: over its limit the `sessionId` is ignored, so nothing is dispatched.
- `GET` and `PATCH /users/me` add `canInterview` and `trialRoundsLeft` from `InterviewAccess.view`.
- Routing is case sensitive. The mount order in [../app.ts](../app.ts) matters: profile scoring and `/users/me` routers mount before `/users`.
- Gating, cooldown and unlocks are server-enforced in services; routes never decide them.
- Contract changes must be reflected in [../../../../packages/contracts/openapi.yaml](../../../../packages/contracts/openapi.yaml).

## Side Effects

- Auth routes write tokens and the refresh cookie. Experience, intelligence, research and admin routes call the AI service. Interview routes create and transition sessions and start LiveKit rooms. Account delete, export and admin seed and delete are destructive or bulk.

## Verification

- Run: `pnpm --filter @interviewiq/api test` (vitest run)
