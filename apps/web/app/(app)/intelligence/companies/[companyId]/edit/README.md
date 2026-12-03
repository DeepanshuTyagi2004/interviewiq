# intelligence/companies/[companyId]/edit route

## Overview

`/intelligence/companies/[companyId]/edit`: enrichment editor page.

## Interface

- `page.tsx` default `EnrichmentPage({ params })` (async `params`: `companyId`): `RequireAdmin` around `EnrichmentEditor` keyed by `companyId`.

## Invariants

- Admin only; the `key` resets editor state when the company changes.

## Side Effects

- None directly.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
