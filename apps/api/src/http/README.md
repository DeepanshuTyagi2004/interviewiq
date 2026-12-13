# http

## Overview

Express plumbing shared by all routers: bearer-token security middleware, request helpers and upload handling, and in-memory auth rate limiting.

## Interface

- `security.ts`: `security(jwt)` (sets `req.auth`), `requireInternalKey(key)`, `isPublicPath`, `isAdminPath`.
- `support.ts`: `router()` (case-sensitive), `userId`, `uuidParam`, `stringParam`, `queryString`, `queryInt`, `requiredBody`, `resumeUpload` (multer, field `file`), `MAX_RESUME_BYTES`, `linkedinPdfUpload`, `MAX_LINKEDIN_PDF_BYTES`, `readLinkedInPdf`, `readResume`, `sendError`, `routerErrors(map)`.
- `rateLimit.ts`: `FixedWindowRateLimiter`, `createAuthRateLimiters`, `DEFAULT_AUTH_RATE_LIMITS`, `createInterviewRateLimiters`, `DEFAULT_INTERVIEW_RATE_LIMITS`, `RateLimitedError` (429), `enforceRateLimit`, `clientIp`, `rateLimitErrors`.

## Invariants

- Public paths: `/api/v1/main/healthcheck`, `/api/v1/main/wake`, `/api/v1/auth/{refresh,logout,register,login,verify-email,forgot-password,reset-password}`, `/api/v1/connections/github/callback`, prefixes `/oauth2`, `/login/oauth2`, `/api/v1/internal`. `resend-verification` is not public.
- `/api/v1/intelligence` and `/api/v1/admin` (case-insensitive) require role ADMIN. Everything else needs a valid Bearer token; unknown paths get 401 before 404.
- The internal key header is `x-internal-api-key`, compared in constant time.
- Rate limiter is per process, fixed window, key count capped; the auth limiters key on `req.ip`, so trust-proxy must be set elsewhere.
- The interview limiters key on the signed-in user id: booking 20/h, reschedule 30/h, prep retry 20/h, warm 60/10 min, readiness with a `sessionId` 600/10 min, go-live 60/10 min. They are code constants (`DEFAULT_INTERVIEW_RATE_LIMITS`), meant never to be met by a person using the pages.
- LinkedIn PDF uploads must start with the `%PDF-` magic bytes; resume uploads are checked for size (6 MB) and a PDF mime type or `.pdf` extension.

## Side Effects

- Writes error responses and `WWW-Authenticate` / `Retry-After` headers.
- Uploads are held in memory (multer). The limiter holds an in-memory Map; no I/O.

## Verification

- Run: `pnpm --filter @interviewiq/api test` (vitest run)
