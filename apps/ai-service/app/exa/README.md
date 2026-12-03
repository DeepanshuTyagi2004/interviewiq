# exa

## Overview

Client for the Exa AI Search API (`https://api.exa.ai/search`), the web search used by brief generation and company research.

## Interface

- `client.py`: `ExaClient`, `build_exa_client()`, `ExaError`, `ExaConfigError`.

## Invariants

- Configuration comes from `Settings` (`EXA_API_KEY`, `EXA_BASE_URL`, `EXA_TIMEOUT_SECONDS`, `EXA_NUM_RESULTS`, `EXA_TYPE`, `EXA_USER_LOCATION`, domain include/exclude lists).
- Rate limits (429) and server errors are retried with a bounded backoff, then raise `ExaError`.

## Side Effects

- HTTPS calls to Exa; each call costs search credit.

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
