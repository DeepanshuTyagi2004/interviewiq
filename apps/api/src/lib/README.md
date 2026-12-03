# lib

## Overview

Small shared utilities: logging, errors, outbound HTTP, crypto, password hashing, JSON helpers, background task tracking.

## Interface

- `logger.ts`: `createLogger({level, pretty})` (pino, service `interviewiq-api`), `silentLogger()`, `Logger`.
- `errors.ts`: `ApiError(status, code, message)`, `InvalidArgumentError`, `BadRequestError`, `resumeTooLarge`, `errorMessage`, `isUniqueViolation` (SQLSTATE 23505), `safeErrorMessage`.
- `http.ts`: `requestText`, `requestJson`, `parseJsonBody`, `UpstreamError` with `UpstreamHttpError`, `UpstreamTransportError`, `UpstreamMalformedError`, `isUpstreamStatus`, `FetchLike`, `OutboundRequest`.
- `crypto.ts`: `TokenCipher` (AES-256-GCM), `sha256Base64Url`, `randomToken`, `secureEquals`.
- `password.ts`: `hashPassword`, `verifyPassword`, `burnPasswordCheck`, `SCRYPT_PARAMS`.
- `canonicalJson.ts`: `canonicalize`, `sortDeep`, `sha256Hex`.
- `json.ts`: `isObject`, `path`, `items`, `asInt`, `asDouble`, `asBoolean`, `asString`, `textOrNull`, `isBlank`, `trimToNull`, `firstNonBlank`, `JsonObject`.
- `background.ts`: `BackgroundTasks` (`run`, `drain`, `size`), `sleep`.

## Invariants

- `TokenCipher` key must decode to 32 bytes; format is [12-byte IV][ciphertext][16-byte tag], base64; decrypt failures surface as "Failed to decrypt token".
- Passwords use async scrypt only; stored as `scrypt$N$r$p$salt$hash`; malformed parameters verify as false.
- `canonicalize` output is key-sorted JSON so content hashes stay stable.
- `requestText` throws `UpstreamHttpError` on non-2xx and strips the query string from error labels; default timeout 120 s.
- `secureEquals` hashes first so lengths do not leak.

## Side Effects

- Outbound HTTP through the injected fetch; pino output (pino-pretty when `pretty`); scrypt CPU/memory use; `BackgroundTasks` runs fire-and-forget promises and logs failures as warnings.

## Verification

- Run: `pnpm --filter @interviewiq/api test` (vitest run)
