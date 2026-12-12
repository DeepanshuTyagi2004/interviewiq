# repositories

## Overview

Persistence classes over Drizzle/Postgres and the MongoDB native driver. Services depend on these; they hold the compare-and-set and locking rules.

## Interface

- `pg.ts`: `UserRepository`, `RefreshTokenRepository`, `AuthTokenRepository`, `CompanyRepository`, `CompanyRoleConfigRepository`, `JobDescriptionRepository`, `GitHubConnectionRepository`, `LeetCodeConnectionRepository`, `PlatformConnectionRepository`, `InterviewSessionRepository`, `ProcessRepository`, `LoopRepository`, `TargetRepository`; `EVAL_RETRY_CAP` (2), `EVAL_RETRY_WINDOW_MS` (1 h).
- `mongo.ts`: `CandidateProfileRepository`, `ProfileFragmentRepository`, `BlueprintSeenRepository`, `RoundReportRepository`, `UserPreferencesRepository`.
- `profileScoring.ts`: `ProfileScoringRepository`, `ProfileAssessmentRunRepository`, `DEFAULT_SCORING_SETTINGS`.
- `linkedinImports.ts`: `LinkedInImportRepository` (`withUserLock`, epoch fencing, draft cap).
- `validationControls.ts`: `ValidationControlsRepository`, `DEFAULT_VALIDATION_CONTROLS`, `VALIDATION_CONTROLS_ID` ("singleton").

## Invariants

- `UserRepository.deleteCascade` runs in one transaction and deletes user-owned Postgres rows with app_user last; it does not touch Mongo.
- `InterviewSessionRepository.insertGuarded` / `rescheduleIfSlotFree` take a per-candidate `pg_advisory_xact_lock`; `slotTaken` ignores CANCELLED, ABORTED_TECHNICAL and COMPLETED. `insertGuarded` also holds the usage caps inside that lock (`open_bookings_limit`, `trial_rounds_used`), so parallel bookings cannot both slip under one.
- An open booking (`countOpenBookings`) is SCHEDULED, PREP_QUEUED, PREP_READY or PREP_FAILED with a slot ahead or passed less than 24 h ago. A used trial round (`countTrialRoundsUsed`) is a round that went live or a booking still open.
- The interviewer dispatch guard is on the session row: `claimDispatch` stamps `last_dispatch_at` only when none was stamped in the debounce window (`releaseDispatch` gives a refused one back); `claimWarmDispatch` counts warm-up dispatches per rolling hour in one statement.
- Compare-and-set methods: `transitionStatus(id, from, to)`, `attachRun` (only when prepRunId is null), `attachEvalRun`, `completeLiveEnd`, `consumeActive` (tokens).
- `LoopRepository.insertIfNoLiveLoop` relies on `uq_loop_live` and returns null on conflict. `TargetRepository.add` is onConflictDoNothing.
- `RoundReportRepository.save` is an idempotent upsert per (sessionId, version) and never overwrites.
- `CandidateProfileRepository.save` sets a new `revision`; `compareAndSet` is optimistic on updatedAt plus revision.
- LinkedIn imports: at most 3 drafts per user (429 `linkedin_draft_limit`), 60 s per-user lease (409 `linkedin_import_busy`).

## Side Effects

- All writes go to Postgres or Mongo. `deleteCascade` and `deleteByUserId` methods delete data. Scoring and import leases are Mongo documents released in `finally`.

## Verification

- Run: `pnpm --filter @interviewiq/api test` (vitest run)
