# research

## Overview

The company research pipeline (spec: `docs/superpowers/specs/2026-10-02-company-research-pipeline-design.md`). A `ResearchRunner` takes catalogue companies through a LangGraph graph (`resolve`, `profile`, `write_draft`) and stores evidence-bound suggestions as `pending_review` drafts. Every run is fully traced for the admin debugger. Pipeline version: `PIPELINE_VERSION` in `models.py` (`research-v5-overview` per the service README).

## Interface

- `api.py` (`router`, prefix `/research`, internal key): `POST /runs`, `GET /runs`, `GET /runs/{run_id}`, `POST /runs/{run_id}/pause`, `/resume`, `/stop`, `PATCH /runs/{run_id}/budget`, `GET /runs/{run_id}/events`, `GET /runs/{run_id}/spans`, `GET /spans/{span_id}`, `GET /companies/state`, `GET /companies/{company_id}/draft`, `POST /drafts/{draft_id}/decision`.
- `runner.py`: `ResearchRunner`, `RunActive`, `RunNotFound`, `NoCompaniesSelected`; `wiring.py`: `build_research_runner()`.
- `graph.py`: `build_company_graph()`, `CompanyState`, `NodeDeps`.
- `gateway.py`: `ResearchIO`, the only path to Exa and the LLM; `budget.py`: `Budget`, `BudgetExhausted`; `fixtures.py`: `FixtureStore` (record/replay).
- `store.py`: `ResearchStore`, `MongoResearchStore`, `ensure_research_indexes()`; `memory_store.py`: `InMemoryResearchStore`.
- `models.py`: `RunStatus`, `ItemStatus`, `Control`, `Mode`, `field()`, `check_transition()`; `coverage.py`, `fields.py`, `chunks.py`, `drafts.py`, `failures.py`, `concurrency.py`, `targets.py` (`fetch_research_targets()`), `cli.py` (`python -m app.research.cli`).
- Subdirectories: [nodes/](./nodes/README.md), [normalize/](./normalize/README.md), [trace/](./trace/README.md).

## Invariants

- `Budget.charge()` runs before each external call and counts in memory before its first await, so concurrent companies cannot overshoot a cap.
- Budget exhaustion, cancellation, replay misses and bad keys never degrade a section; they pause, stop or fail loudly (`failures.py`).
- Replay mode serves only recorded responses and fails loudly on a miss.
- New runs pin `pipeline_version` and `node_order`; incompatible saved checkpoints fail with `PipelineVersionMismatch` instead of resuming.
- Drafts are suggestions only; the pipeline never writes the API's manual enrichment store.
- Errors from `api.py` use the `{code, message}` envelope.

## Side Effects

- Exa searches and LLM calls (counted against per-run caps).
- Writes the research collections (`research_runs`, `research_items`, `research_spans`, `research_events`, `research_payloads`, `research_sources`, `research_extracts`, `company_research_state`, `company_drafts`).
- Reads research targets from interviewiq-api; `record` mode writes real web text under `RESEARCH_FIXTURES_DIR`.
- Scheduled weekly by `RESEARCH_CRON` when `SCHEDULER_ENABLED=true`.

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
