# services

## Overview

Application services: mostly classes built in [../container.ts](../container.ts) with injected repositories and clients, plus pure helpers. This is where business rules, gating and orchestration live.

## Interface

- Accounts: `UserService` (Google linking, roles, rename), `AccountDeletionService`, `AccountExportService`, `PreferencesService`.
- Profile: `CandidateProfileService`, `ProfileService` (GitHub refresh and disconnect), `LinkedInImportService`, `assembleProfileBands` (descriptive only), `ProfileScoringService` (`RECALCULATION_LIMIT` 3, `scoringWeek`).
- Catalogue and research: `CatalogueSeeder`, `CompanyEnrichmentService`, `companyDraftPublication`, `COMPANY_SECTORS`, enrichment prefill builders (`companyPrefill`, `jdPrefill`, `mergePrefill`, ...), `isHiddenCompany`, `visibleJds`, `resolveJdBrief`, `briefRounds`, `JdFitService`.
- Loops: `LoopService` (processes, loops, targets, official graph).
- Interviews: `InterviewSessionService` (`SLOT_MINUTES` 60, `InterviewSessionError`), `InterviewAccess` (`assertCanInterview`), `LiveAvailability`, `LiveSessionService` (`REDISPATCH_AFTER_MS` 30000), `BlueprintPrepService` (`PREP_VERSION` "packs-1", `fingerprint`, `resolveRound`), `RoundEvaluationService` (`DISPUTE_WINDOW_DAYS` 14, `MAX_DISPUTES` 3, `MAX_START_FAILURES` 3), `toRoundReport` and `reportExtras` in `reportMapper.ts`.

## Invariants

- `PREP_VERSION` must equal the AI service's prep version; it is part of the prep fingerprint. Auto-retry for transient prep codes is 2 per hour.
- Interview booking, reschedule, prep retry, go-live and warm need role CANDIDATE or ADMIN, read from the DB each call (403 `interview_access_required`). `LiveAvailability` is only the global `LIVE_INTERVIEWER_AVAILABLE` switch.
- LIVE_IN_PROGRESS is entered only by a compare-and-set from PREP_READY; `endFromInterviewer` is idempotent; blueprint contents never reach the client.
- Disputes: max 3 per report, 14 days, a re-check never lowers a score; a failed evaluation has no cooldown.
- Profile scoring: at most 3 AI assessment runs per user per rolling week; the score excludes LLM_ASSESSMENT fragments and disconnected sources.
- Account deletion checks first (typed email, password, no live session), purges the AI service before local deletes and deletes the user row last so a retry converges.
- Company publishing is revision compare-and-set (409 `enrichment_stale`); JD identity is immutable after publish. `CatalogueSeeder` only backfills null fields.
- Readiness is reported only for loops that count toward it; `nextRound` appears only after a pass.
- LinkedIn PDFs are never stored; drafts expire in 24 h; import is gated by the `linkedinImportEnabled` validation control.
- JD fit is computed on request and never stored.

## Side Effects

- Postgres and Mongo writes through repositories; AI-service calls (prep runs, evaluation runs, research, resume and LinkedIn parse, purge); LiveKit token minting and room dispatch; GitHub grant revoke on deletion; background tasks through `BackgroundTasks`; logs.

## Verification

- Run: `pnpm --filter @interviewiq/api test` (vitest run)
