# lib/api-client

## Overview

The authenticated fetch client and its error type. Types for API DTOs come from [generated](./generated/README.md); [endpoints](./endpoints/README.md) is a small re-export shim.

## Interface

- `apiFetch<T>(path, options)`: JSON by default; options include `json` and `retryAuth`.
- `apiStream(path, options)`: returns the raw `Response` for NDJSON streams; throws `ApiFetchError` on non-2xx before streaming.
- `RequestOptions`, `ApiFetchError` (`status`, `code`, `message`), `toApiFetchError(res)`.
- Children: [endpoints](./endpoints/README.md), [generated](./generated/README.md).

## Invariants

- Sends the in-memory access token as `Authorization: Bearer`.
- On a 401 (unless `retryAuth: false`) it calls `refresh()` once and retries once; if refresh fails the original 401 is thrown.
- A 204 returns `undefined`; `FormData` bodies get no JSON content type.
- A retry resends the same options, so a one-shot stream body may not replay.
- Errors follow the API's `{ code, message }` envelope, with a fallback message when the body is not JSON.

## Side Effects

- `fetch` to `NEXT_PUBLIC_API_URL` (default same origin); reads that env var at module load. No storage writes.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
