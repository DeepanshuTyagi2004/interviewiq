# constants/research

## Overview

Constants for the admin company-research console: endpoints, query keys, polling, console limits and the research node order.

## Interface

- `RESEARCH_ENDPOINTS`: companies, company, seed, draft, draftDecision (approve or reject), runs, run, control (pause, resume, stop), budget, events, spans, span (under `/api/v1/admin/...`).
- `RESEARCH_QUERY_KEYS`: companies, draft, runs, run, spans, span, events.
- `RESEARCH_POLLING`: `liveMs` 1000, `spansMs` 2000, `listsMs` 5000.
- `CONSOLE_MAX_ROWS` 2000, `EVENTS_PAGE_LIMIT` 500, `COPY_BUNDLE_MAX_CHARS` 40_000.
- `NODE_ORDER` (`resolve`, `profile`, `write_draft`) and type `NodeName`.

## Invariants

- `NODE_ORDER` is a manual mirror of the AI service's `NODE_ORDER` in `apps/ai-service/app/research/models.py`; keep them in sync.
- `RESEARCH_QUERY_KEYS` has `as const` on its members, not on the outer object.

## Side Effects

- None.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
