# jobs route

## Overview

`/jobs`: the company library, with sub-routes for a company's roles and a single JD roadmap.

## Interface

- `page.tsx` default `JobsPage({ searchParams })`: redirects old `?company=<slug>` links to `/jobs/c/<slug>`, otherwise renders `CompanyLibrary`.
- Subdirectories:
  - [[jobId]](./[jobId]/README.md): `/jobs/[jobId]`: one JD's roadmap.
  - [_components](./_components/README.md): Company library and role list UI.
  - [c](./c/README.md): Container for company-slug routes under `/jobs/c`.

## Invariants

- `searchParams` is async; the company slug is URL-encoded in the redirect.

## Side Effects

- Redirect only.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
