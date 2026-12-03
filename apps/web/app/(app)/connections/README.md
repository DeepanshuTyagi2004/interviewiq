# connections route

## Overview

`/connections`: the page where a user connects optional sources (GitHub, LeetCode, coding platforms, LinkedIn PDF, resume).

## Interface

- `page.tsx` default `ConnectionsPage({ searchParams })`: awaits `?error=`, maps it to a source with `errorToSource` (a GitHub error highlights the GitHub row), renders `PageHeader`, `ConnectionsGrid` and `ConnectionsAside`.
- Subdirectories:
  - [_components](./_components/README.md): Route-private UI for the Connections page; also reused by onboarding's Sources step and the profile page.

## Invariants

- `searchParams` is async. Only a GitHub-flavoured `error` value is mapped to a source; anything else is ignored.
- Sources are optional and additive; copy says only public data is read.

## Side Effects

- None in the page itself; the child components start OAuth redirects, uploads and mutations.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
