# constants/intelligence

## Overview

Constants for the admin Intelligence area: the scrape job, briefs, the question bank and admin user/role management. These are admin-only backend proxies; the browser never reaches the AI service directly.

## Interface

- `INTELLIGENCE_ENDPOINTS`: scrape run/stop/status, briefs, briefs clear, question collect, questions, question stats, question generate (under `/api/v1/intelligence/...`).
- `ADMIN_USER_ENDPOINTS`: `list` (`/api/v1/admin/users`) and `role(id)`.
- `INTELLIGENCE_QUERY_KEYS`: `scrapeStatus`, `users`, `questions`, `questionStats`.
- `INTELLIGENCE_POLLING`: `{ statusIntervalMs: 1500 }`.

## Invariants

- `as const` throughout.

## Side Effects

- None.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
