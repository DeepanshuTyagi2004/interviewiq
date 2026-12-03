# jobs/c/[slug] route

## Overview

`/jobs/c/[slug]`: one company's roles.

## Interface

- `page.tsx` default `CompanyRolesPage({ params })` (async `params`: `slug`) renders `CompanyRoles` inside `Suspense` (it reads URL search params).

## Invariants

- `Suspense` is required because the filters use `useSearchParams`.

## Side Effects

- None directly.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
