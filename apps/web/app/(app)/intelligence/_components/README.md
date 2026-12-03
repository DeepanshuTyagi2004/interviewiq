# intelligence/_components

## Overview

Admin console tabs and shared viewers.

## Interface

- Tabs: `DiagnosticsTab` (`useProfileDiagnostics`), `ProblemBankTab` (`useProblemBank`, `useQuestionBankStats`, `useScrapeStatus`, `useTriggerCollect`, `useTriggerQuestionGeneration`), `AccessControlPanel` (`useUsers`, `useUpdateUserRole`), `LiveProfileTab` (+ `copyLiveProfileTrace`).
- Shared: `ExpandableRow`, `GeneratedBriefCard` (`useBrief`), `ComboDetailCard`, `LogStream`, `viewers.tsx` (`JsonViewer`, `TextViewer`, `ViewerSection`, `ExtLink`, `TopicChip`, `UrlList`, `RoundTrust`, `SourceFunnel`, `ThoughtBlock`), `pills.ts`, `fields.ts`.
- Subdirectories:
  - [enrichment](./enrichment/README.md): Admin editor for a company's enrichment data (roles and rounds).
  - [evaluations](./evaluations/README.md): Admin view of post-interview evaluation runs.
  - [prep](./prep/README.md): Interview prep diagnostics tab: runs, stage traces, blueprint, version diffs and benchmarks.
  - [research](./research/README.md): Admin research debugger and company list.

## Invariants

- Admin-only screens; `pills.ts` uses a monochrome palette where weight, not hue, carries meaning (brand = live, alert = failed).
- `AccessControlPanel` changes the USER / CANDIDATE / ADMIN role that gates interview entry.

## Side Effects

- Admin mutations: role updates, problem-bank collection and question generation triggers; `LiveProfileTab` streams stage output from the API.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
