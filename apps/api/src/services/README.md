# services

## Overview

Application services: mostly classes built in [../container.ts](../container.ts) with injected repositories and clients, plus pure helpers. This is where business rules, gating and orchestration live.

## Interface

- Accounts: `UserService` (Google linking, roles, rename), `AccountDeletionService`, `AccountExportService`, `PreferencesService`.
- Profile: `CandidateProfileService`, `ProfileService` (GitHub refresh and disconnect), `LinkedInImportService`, `assembleProfileBands` (descriptive only), `ProfileScoringService` (`RECALCULATION_LIMIT` 3, `scoringWeek`).
- Catalogue and research: `CatalogueSeeder`, `CompanyEnrichmentService`, `companyDraftPublication`, `COMPANY_SECTORS`, enrichment prefill builders (`companyPrefill`, `jdPrefill`, `mergePrefill`, ...), `isHiddenCompany`, `visibleJds`, `resolveJdBrief`, `briefRounds`, `JdFitService`.
- Loops: `LoopService` (processes, loops, targets, official graph).
- Interviews: `InterviewSessionService` (`SLOT_MINUTES` 60, `InterviewSessionError`), `InterviewAccess` (`assertCanInterview`, `assertCanBook`, `assertCanGoLive`, `view`), `LiveAvailability`, `LiveSessionService` (`REDISPATCH_AFTER_MS` 30000, `DEFAULT_WARM_DISPATCHES_PER_HOUR` 6), `BlueprintPrepService` (`PREP_VERSION` "packs-1", `fingerprint`, `resolveRound`), `RoundEvaluationService` (`DISPUTE_WINDOW_DAYS` 14, `MAX_DISPUTES` 3, `MAX_START_FAILURES` 3), `toRoundReport` and `reportExtras` in `reportMapper.ts`.

## Invariants

- `PREP_VERSION` must equal the AI service's prep version; it is part of the prep fingerprint. Auto-retry for transient prep codes is 2 per hour.
- Interview booking, reschedule, prep retry, go-live and warm need role CANDIDATE or ADMIN, read from the DB each call (403 `interview_access_required`). `LiveAvailability` is only the global `LIVE_INTERVIEWER_AVAILABLE` switch.
- Self-serve trial (`SELF_SERVE_TRIAL_ROUNDS`, default 0 = off): a plain USER may book and take that many rounds in total, counted from stored sessions (rounds that went live plus bookings still open; a booking cancelled before it started gives its round back). Past it, booking is 403 `trial_rounds_used`; rounds already booked stay usable.
- Usage caps, admins exempt: `OPEN_BOOKINGS_CAP` (default 5) at booking, 409 `open_bookings_limit`; `LIVE_ROUNDS_PER_DAY_CAP` (default 5, rolling 24 h) at PREP_READY to LIVE only, never on a resume, 429 `live_rounds_limit`. 0 switches a cap off.
- A plain (non-loop) booking is refused with 409 `round_cooldown` while any round of the same candidate, JD and round type has a retake date ahead (`PLAIN_BOOKING_COOLDOWN_ENFORCED`, default on). Cooldown lengths are unchanged (`domain/evaluation.ts`).
- The interviewer dispatch is debounced 30 s on the session row (`last_dispatch_at`), and a warm-up may start at most `WARM_DISPATCHES_PER_HOUR` (default 6) dispatches per session per hour; go-live is never limited by that count.
- The live context carries `preferences: { language, voice, pace }` from the candidate's settings, resolved over the defaults; an unreadable settings store falls back to the defaults.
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
