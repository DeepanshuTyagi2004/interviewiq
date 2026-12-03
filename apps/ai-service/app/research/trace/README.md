# research/trace

## Overview

Full-verbosity tracing for research runs: spans carrying complete inputs and outputs, an append-only event log, and large payloads offloaded to their own collection. The admin debugger in the web app reads this.

## Interface

- `tracer.py`: `Tracer`, `SpanHandle`, `hydrate_span()`, `new_id()`, `utcnow()`, `INLINE_LIMIT_BYTES`.
- `context.py`: context variables the runner binds per run, company and span.
- `errors.py`: `error_info()`, `code_ref()`; type, message, traceback and the innermost pipeline frame.
- `log_handler.py`: `ResearchLogHandler`; forwards log records inside a run as `log` events.
- `redact.py`: `redact()`, `secrets_from_settings()`.

## Invariants

- Redaction is applied before anything reaches Mongo or the admin UI.
- Events carry a per-run monotonic `seq`.
- Values over `INLINE_LIMIT_BYTES` go to `research_payloads`, not inline.

## Side Effects

- Writes `research_spans`, `research_events` and `research_payloads` through the research store.
- Installs a logging handler (attached in `app/main.py` lifespan).

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
