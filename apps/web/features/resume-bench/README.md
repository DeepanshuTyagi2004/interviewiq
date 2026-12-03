# resume-bench

## Overview

Admin client for instrumented resume-parse runs: upload a PDF, poll the run, list recent runs.

## Interface

- `startResumeRun(file)`, `getResumeRun(runId, after)`, `listResumeRuns`, `useStartResumeRun`, `useResumeRun(runId)` (built on `useRunPolling`). Endpoints under `/api/v1/intelligence/resume/parse`.

## Invariants

- `after` is the last seen log `seq`; upload is multipart with no JSON content type; no size check here.

## Side Effects

- Upload starts a server-side parse run.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
