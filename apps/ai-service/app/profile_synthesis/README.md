# profile_synthesis (stub — not implemented in this task)

Home for **candidate profile synthesis** — turning normalized GitHub/LeetCode/resume
fragments into the descriptive profile summary (the `ProfileSummary` contract).

Today this logic lives in interviewiq-api (`synthesis` package). The longer-term
plan is to move all LLM orchestration here so the backend holds no LLM calls. When
that move happens it lands in this module and reuses the shared `LLMClient`
(`complete_json`) — descriptive only, no scoring, per project rules.

Out of scope for the scraping/intelligence task. Stub kept so the structure
reflects the service's full intended scope.

## Interface
- `__init__.py` only, and it is empty. No public symbols, routes or functions exist yet.
- When implemented it is expected to reuse the shared `LLMClient` from [`app/llm`](../llm/README.md).

## Invariants
- Descriptive only: no scores, ranks or comparative metrics in the synthesis output (project rule). Profile scoring is a separate contract in [`app/profile_scoring`](../profile_scoring/README.md).
- Synthesis stays source-agnostic and must work from any subset of connected sources.

## Side Effects
- None today.

## Verification
- Run: `pnpm --filter @interviewiq/ai-service test`
