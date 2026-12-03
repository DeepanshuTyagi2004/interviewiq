# jobs/[jobId] route

## Overview

`/jobs/[jobId]`: one JD's roadmap.

## Interface

- `page.tsx` default `JobDetailPage({ params })` (async `params`: `jobId`) renders `Roadmap` with `jdId`.
- Subdirectories:
  - [_components](./_components/README.md): The JD roadmap: suggested process, brief insights and the user's match.

## Invariants

- `jobId` is a JD id, not a company slug.

## Side Effects

- None directly.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
