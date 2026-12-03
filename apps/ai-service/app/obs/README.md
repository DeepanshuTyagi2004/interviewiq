# obs

## Overview

Optional observability helpers. Currently one thing: a Langfuse tracing span that is lazy and fail-safe.

## Interface

- `tracing.py`: `span()`, a context manager that wraps a block in a Langfuse span.
- `__init__.py`: re-exports the helper.

## Invariants

- A no-op unless `settings.langfuse_enabled` and both Langfuse keys are set; the `langfuse` package is imported lazily.
- Tracing must never raise into the caller.

## Side Effects

- When enabled, sends spans to Langfuse over the network.

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
