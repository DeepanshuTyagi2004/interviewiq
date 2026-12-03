# profile/api

## Overview

Thin `apiFetch` wrappers for reading the profile and connecting or disconnecting sources.

## Interface

- `getMyProfile` (GET `/api/v1/profile/me`), `connectLeetCode`, `disconnectLeetCode`, `disconnectGithub`, `connectPlatform(platform, handle)`, `disconnectPlatform(platform)`; types `LeetCodeConnectResponse`, `PlatformConnectResponse`.

## Invariants

- Connects are asynchronous: the server validates input, then collects in the background. Errors surface as `ApiFetchError` codes (for example `platform_user_not_found`, `platform_handle_invalid`).
- There is no GitHub connect here (OAuth lives elsewhere).

## Side Effects

- Connect starts server-side collection; disconnect deletes the connection and its fragment. No client cache writes (hooks invalidate).

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
