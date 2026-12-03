# intelligence/_components/research

## Overview

Admin research debugger and company list.

## Interface

- `CompaniesTab` (`useAdminCompanies`, `useStartRun`, `useSeedCompanies`, `useUpdateCompany`, `useDeleteCompany`), `AddCompanyForm` (+ `parseAliasInput`), `DraftReviewDialog` (`useCompanyDraft`, `useDecideDraft`), `DraftResearchReport`.
- `RunsTab` (`useResearchRun(s)`, `useRunEvents`, `useRunSpans`), `RunControlBar` (`useRunControl`), `BudgetMeters` (`useRaiseBudget`), `TraceTree`, `SpanDetail` (`useSpanDetail`), `LiveConsole`, `GraphMiniMap` / `GraphMiniMapInner`, `PayloadViewer` (Monaco).

## Invariants

- Every selection in the Runs tab lives in the URL.
- Reaching a budget cap auto-pauses a run; raise the cap, then resume.
- `PayloadViewer` is read-only.

## Side Effects

- Admin mutations: start, pause, resume, stop runs; raise budgets; approve or reject drafts; create, update, delete, seed companies.
- `LiveConsole` follows live trace events by polling: runs, spans and events refetch while the run is active, and the spans and event tail are fetched once more when it stops. The companies and runs lists poll too.
- Stop asks for a second click to confirm, and deleting a company asks for confirmation. `PayloadViewer` and `GraphMiniMapInner` load lazily through `next/dynamic`.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
