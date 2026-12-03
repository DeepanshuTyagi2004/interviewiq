# llm

## Overview

LLM client layer. Callers depend on the abstract `LLMClient`; provider clients plug in behind it. With `OPENROUTER_API_KEY` set (the default since 2026-12-02), every non-live call goes to OpenRouter first on a tier model: `LLM_FAST_MODEL` for resume and LinkedIn parsing, research, briefs and question labels; `LLM_SMART_MODEL` for blueprints, question content and profile scoring. OpenRouter itself retries `LLM_FALLBACK_MODELS` in order. Gemini is then skipped; Groq, Cloudflare and Google AI Studio remain fallbacks only when their keys are set. Without OpenRouter, routed calls go Gemini first when `GEMINI_API_KEY` is set, then Groq models, then Cloudflare Workers AI, then Google AI Studio. The Decisions API client serves the decision gates.

## Interface

- `client.py`: `LLMClient`, `LLMResult`, `LLMError`, `parse_json()`, `extract_thought()`, `gather_capped()`, factories `build_llm_client()`, `build_research_llm_client()`, `build_profile_scoring_llm_client()`, `build_resume_llm_client()`.
- `openrouter_client.py`: `OpenRouterClient` (tier model, OpenRouter `models` fallback, 400/401/402/403/404 fail at once); `build_task_llm_client()` in `client.py`.
- `gemini_client.py`: `GeminiClient`; `research_client.py`: `ResearchLLMClient` (deadline-bounded routing); `research_google.py`: `ResearchGoogleClient`; `cloudflare_client.py`: `CloudflareLLMClient`; `chain.py`: `FallbackLLMClient`.
- `research_quota.py`: `QuotaLedger`, `Reservation`.
- `structured.py`: `complete_structured()`, validate-and-repair over `LLMClient`.
- `decisions.py`: `DecisionsClient`, `Decision`, `DecisionsUnavailable`, `shared_decisions_client()`, `close_shared_decisions_client()`.

## Invariants

- API keys are never logged and travel in headers, not URLs.
- A 429 cools a key; a 401/403 quarantines it; a truncated or non-JSON reply gets at most one repair per model.
- The research quota ledgers reserve before dispatch and are local to one client, not shared across replicas.
- The Decisions client has a circuit breaker (`BREAKER_FAILURES`, `BREAKER_OPEN_SECONDS`); failures raise `DecisionsUnavailable`; the gate layer (`app/gates/core.py`) turns any failure into an unknown verdict.

## Side Effects

- HTTPS calls to Gemini, Groq, Cloudflare Workers AI, Google AI Studio and OpenRouter; these cost money or free-tier quota.
- In-process cooldown and quota state.

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
