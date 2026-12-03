# intelligence/_components/enrichment

## Overview

Admin editor for a company's enrichment data (roles and rounds).

## Interface

- `EnrichmentEditor` (`useAdminCompanies`, `useQuery`, `useMutation`), `RoleEditor`, `RoundsCanvas`, `Fields.tsx` (`TextField`, `ListField`, `NumberField`, `VerifiedField`).

## Invariants

- Only one role workspace is mounted at a time; its document, selection and layout live above the dialog.

## Side Effects

- Saves company enrichment documents through the API: save draft (private) and, after a confirmation dialog, publish, which makes the company, roles and rounds public at once and invalidates the `jobs` queries. Writes carry the saved `revision`; a mismatch shows as a conflict. Prefill from research saves a draft and never publishes.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
