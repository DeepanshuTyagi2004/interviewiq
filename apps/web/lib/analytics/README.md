# lib/analytics

## Overview

PostHog setup, event names and URL redaction.

## Interface

- `EVENTS`: `signup_completed`, `interview_started`, `interview_completed`; type `EventName`.
- `initPostHog()`: one-time init; also re-exports `posthog`.
- `redactUrl(value)`: replaces the values of `token`, `code`, `state` query params with `[redacted]`.
- `redactProperties(props)`: shallow redaction of every string property.

## Invariants

- `posthog.ts` is `"use client"`; init is skipped on the server and when `NEXT_PUBLIC_POSTHOG_KEY` is unset.
- `capture_pageview` is false; every event passes `before_send`, which redacts URL-bearing properties (one-time verification and reset tokens appear in URLs).
- Redaction covers only those three query keys and is shallow.

## Side Effects

- Sends events to `NEXT_PUBLIC_POSTHOG_HOST` (default `https://us.i.posthog.com`); reads both PostHog env vars.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
