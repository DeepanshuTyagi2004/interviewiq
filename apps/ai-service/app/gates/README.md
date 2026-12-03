# gates

## Overview

Decision gates: a cheap yes/no question put to the Decisions model (TypeSafe Jev via OpenRouter) before, or beside, an expensive LLM call. Each gate runs in a mode (`off`, `shadow`, `on`) set in `Settings`; all current gates default to `shadow`, so they log what Jev said without skipping any call.

## Interface

- `core.py`: `Gate`, `GateMode`, `Verdict`, `GatedResult`, `run_gated()`, `state_hash()`.
- Gate state builders: `research.py` `window_state()`, `briefs.py` `source_state()`, `keys.py` `key_state()`.
- `log.py`: `GateLog`, `MongoGateLog`, `MemoryGateLog`, `ensure_gate_log_indexes()`, `build_gate()`, collection `COLLECTION`.
- `evaluate.py`: pure sweep of skip thresholds over (Jev p_yes, LLM verdict) pairs: `sweep()`, `recommend()`, `report_markdown()`, `DEFAULT_THRESHOLDS`.
- `history.py`: loaders of gate-eval data; `judge.py`: quick-screen judge on Jev (`compare()`, `verdict_from()`).

## Invariants

- A gate never raises (except `CancelledError`): any failure is an unknown verdict, and the real LLM call proceeds.
- A skip needs the gate in `on` mode and a score below its skip threshold; an audit rate re-asks a share of skipped items.
- Gate log documents expire after `DECISION_GATE_LOG_TTL_DAYS`.

## Side Effects

- Calls to the OpenRouter Decisions API (`DECISIONS_URL`, `DECISIONS_MODEL`).
- Writes one gate-log document per gated call to MongoDB.

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
