# jobs

## Overview

Background jobs and the tiny scheduler that runs them. Wiring (initial delays, periods) is in [../index.ts](../index.ts) and the jobs are built in [../container.ts](../container.ts).

## Interface

- `scheduler.ts`: `fixedDelay(name, task, {initialDelayMs, delayMs}, log)`, `fixedRate(name, task, {initialDelayMs, periodMs}, log)`, `ScheduledTask` (`stop`, `idle`).
- `jobs.ts`: `BlueprintReconcileJob.tick()`, `EvaluationReconcileJob.tick()`, `LiveSessionSweepJob.tick()`, `GitHubRefreshJob.refreshAll()`, `LeetCodeRefreshJob.refreshAll()`, `PlatformRefreshJob.refreshAll()`; constants `SWEEP_GRACE_MINUTES` (30), `CEILING_FACTOR` (1.5).
- `profileScoring.ts`: `ProfileScoringJob.runDue()` (calls `runBatch("weekly")`).

## Invariants

- Runs never overlap; errors are logged, never thrown, and the next run is scheduled in `finally`.
- Blueprint reconcile first moves a SCHEDULED session to PREP_QUEUED by compare-and-set; sessions with a prepRunId are collected; PREP_READY sessions further out than the cutoff are refresh candidates.
- Evaluation reconcile starts pending runs and retries failed ones unless the code is in `FINAL_EVAL_CODES`.
- Live sweep moves a LIVE_IN_PROGRESS session older than 1.5 x its minutes plus 30 min to ABORTED_TECHNICAL (endedReason `technical`).
- Per-connection refresh failures are logged without the token.

## Side Effects

- Session status writes through the session repository; calls into blueprint prep, round evaluation, profile service, LeetCode and platform collectors (outbound HTTP).
- Timers exist only in `scheduler.ts`. Logs only otherwise.

## Verification

- Run: `pnpm --filter @interviewiq/api test` (vitest run)
