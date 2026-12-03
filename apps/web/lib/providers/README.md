# lib/providers

## Overview

App-wide React providers mounted from the root layout.

## Interface

- `PostHogProvider` (calls `initPostHog()` on mount), `QueryProvider`, `ThemeProvider` (+ `THEME_STORAGE_KEY` = `"iq-theme"`, `useTheme`), `WakeServices`.

## Invariants

- `ThemeProvider`: class attribute, default theme light, system theme off.
- `QueryProvider`: stale time 60 s, no refetch on window focus; no retry on a 4xx `ApiFetchError`, otherwise up to 3 retries; devtools only in development.
- `WakeServices` is best-effort, ignores errors and renders nothing.

## Side Effects

- `ThemeProvider` writes `iq-theme` to localStorage and the class on `<html>`.
- `WakeServices` GETs `/api/v1/main/wake` (no auth, no-store) to wake scaled-to-zero services.
- `PostHogProvider` initialises the PostHog SDK.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
