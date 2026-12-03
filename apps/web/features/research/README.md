# research

## Overview

Admin client for the company-research pipeline: companies and drafts, runs with controls and budgets, the event console, span traces, enrichment documents, deep links and copy-for-Claude bundles.

## Interface

- `api.ts` (under `/api/v1/admin`): company CRUD and `seedCompanies`, `getCompanyDraft`, `approveCompanyDraft`, `rejectCompanyDraft`, `listRuns`, `getRun`, `startRun`, `controlRun`, `raiseBudget`, `listRunEvents`, `listRunSpans`, `getSpan`, `collectRunExport`.
- `hooks.ts`: `useAdminCompanies`, `useResearchRuns`, `useResearchRun`, `useRunSpans`, `useSpanDetail`, `useRunEvents`, `useStartRun`, `useRunControl`, `useRaiseBudget`, `useCompanyDraft`, `useDecideDraft`, company mutations.
- `enrichment.ts`: `getEnrichment`, `prefillEnrichment`, `saveEnrichment`, `publishEnrichment`, `cleanDocument`, `publicationIssues`. Also `status.ts`, `trace-tree.ts`, `event-filters.ts`, `copy-bundle.ts`, `deep-link.ts`, `time.ts`, `clipboard.ts`; `testing.ts` holds test builders and is not exported.

## Invariants

- `runControls` mirrors the ai-service transition rules; all disabled while a control is pending.
- The event console keeps at most `CONSOLE_MAX_ROWS` (2000) rows; trimming stops after "Load older".
- `publicationIssues` requires a verified company, at least one role, and verified named rounds; duration is an integer 1 to 240; source URLs are http(s) without credentials. `cleanDocument` throws on an invalid level.
- `useResearchRun` polls 1000 ms while active; lists poll every 5 s.

## Side Effects

- Mutations change companies, drafts, runs, budgets and run state; `copyText` writes the clipboard with a toast; `downloadJson` creates a Blob download.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
