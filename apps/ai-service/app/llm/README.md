# llm

## Overview

LLM client layer. OpenRouter is the only provider: one transport (`OpenRouterClient`), selected by tier. `LLM_FAST_MODEL` serves resume and LinkedIn parsing, research, briefs and question labels. `LLM_SMART_MODEL` serves blueprints, question content and profile scoring. Both default to `deepseek/deepseek-v4.1-flash-1017`. OpenRouter retries `LLM_FALLBACK_MODELS` in order (default `anthropic/claude-haiku-5.5`) when the tier model errors or is down. No `reasoning` field is sent on the fast and smart tiers. Each task builds its client with its own output cap and deadline (see below). Grading and the live interviewer use their own models through `OpenRouterChat` (`EVALUATION_*`, `INTERVIEWER_*`). The Decisions API client serves the decision gates.

Per-task caps and deadlines (`build_task_llm_client`): research `RESEARCH_MAX_OUTPUT_TOKENS` and `RESEARCH_LLM_DEADLINE_SECONDS`; profile scoring `PROFILE_SCORING_MAX_OUTPUT_TOKENS` and `PROFILE_SCORING_LLM_DEADLINE_SECONDS`; resume `RESUME_MAX_OUTPUT_TOKENS` (8192) and `RESUME_DEADLINE_SECONDS` (110); question content `QUESTION_CONTENT_MAX_OUTPUT_TOKENS`, `QUESTION_CONTENT_GROUNDED_MAX_OUTPUT_TOKENS` and `QUESTION_CONTENT_DEADLINE_SECONDS`; blueprint `BLUEPRINT_OPENROUTER_MAX_OUTPUT_TOKENS` and `BLUEPRINT_DEADLINE_SECONDS`.

## Interface

- `client.py`: `LLMClient` (base class of `OpenRouterClient`), `LLMResult`, `LLMError`, `parse_json()`, `extract_thought()`, `gather_capped()`, factories `build_task_llm_client()`, `build_llm_client()`, `build_research_llm_client()`, `build_profile_scoring_llm_client()`, `build_resume_llm_client()`.
- `openrouter_client.py`: `OpenRouterClient` (tier model, OpenRouter `models` fallback, 400/401/402/403/404 fail at once).
- `structured.py`: `complete_structured()`, validate-and-repair over `LLMClient`.
- `decisions.py`: `DecisionsClient`, `Decision`, `DecisionsUnavailable`, `shared_decisions_client()`, `close_shared_decisions_client()`.

## Invariants

- API keys are never logged and travel in headers, not URLs.
- `LLMClient.complete_full` re-asks when OpenRouter answers HTTP 200 with no salvageable JSON, up to 6 attempts plus one per configured key. Callers such as blueprint `_complete` add their own transient retries, and the per-call deadline bounds the whole sequence. A 400/401/402/403/404 from OpenRouter (bad model id, bad key, exhausted balance) raises at once with no retry on the backup model.
- The Decisions client has a circuit breaker (`BREAKER_FAILURES`, `BREAKER_OPEN_SECONDS`); failures raise `DecisionsUnavailable`; the gate layer (`app/gates/core.py`) turns any failure into an unknown verdict.

## Side Effects

- HTTPS calls to OpenRouter; these cost money.

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`

Blueprint reasoning and review: `BLUEPRINT_REASONING` (default blank: the `reasoning` field is not sent; `none` or `off` sends `{"enabled": false}`; any other value is an effort level sent as `{"effort": value}`), `BLUEPRINT_REVIEW_REASONING` (default `none`, same values; used only by `build_review_llm`, so review calls do not think while blueprint calls follow `BLUEPRINT_REASONING`) and `BLUEPRINT_REVIEW_DEADLINE_SECONDS` (60, min 5; deadline of the review call built by `build_review_llm`). `build_task_llm_client` and `OpenRouterClient` take two more options: `reasoning` (a dict added to the request as `reasoning`) and `retry_bad_reply` (default true; false makes a malformed or empty 200 raise `LLMError` at once instead of cooling and retrying). `LLMError.reason` is `bad_reply` (malformed or unparseable 200) or `output_cap` (200 with no content and `finish_reason` `length`). A bad reply logs one warning with finish reasons, token counts, reasoning length and, only for a client built with `retry_bad_reply=False` (the review and blueprint prose), the first 300 characters of the reply; every other client logs lengths only. Never the prompt or key.
