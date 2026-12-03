# research/nodes

## Overview

The LangGraph nodes of the per-company research graph (`app/research/graph.py`). The current graph runs `resolve`, `profile` and `write_draft`; the culture (`compensation.py`) and roles nodes remain for historical data but are no longer in the running graph.

## Interface

- `resolve.py`: `resolve()`, `ResolveOutput`; canonical name, website, aliases and a duplicate check.
- `profile.py`: `profile()`, `build_profile()`; overview research (no evidence is a valid, explicitly unavailable result).
- `write_draft.py`: `write_draft()`; persists a `pending_review` draft with a diff against the last approved snapshot.
- `evidence.py`: source-bound extraction and grounding: `research()`, `ground()`, `ground_page_claims()`, `parse_claim()`, `Claim`, `SourceSpan`, `ResearchOutcome`, `cap_unverified()`.
- `compensation.py`: `compensation()`, `build_culture()`; `roles.py`: `roles()`, `build_row()`, `role_key()`; `role_corroboration.py`: `corroborate()`, `employment_signals()`.

## Invariants

- A likely duplicate never blocks a run; it lands on the draft as a `possible_duplicate`.
- If nothing changed since the latest draft, `write_draft` writes nothing and reports "unchanged".
- Claims must be backed by a verbatim quote from the source; unsupported data stays unavailable.
- Nodes reach the outside world only through `ResearchIO` (`app/research/gateway.py`).

## Side Effects

- Exa searches and LLM calls via `ResearchIO`, counted against the run budget.
- `write_draft` writes to the `company_drafts` collection; it never writes the API's manual enrichment store.

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
