# Webhook Routes

## Overview

Next.js route handlers for provider webhooks. Both are unimplemented stubs.

## Subdirectories & Boundaries

- [`github/`](./github/README.md): `POST /api/webhooks/github`.
- [`razorpay/`](./razorpay/README.md): `POST /api/webhooks/razorpay`.

## Invariants

- Next.js API routes here are limited to webhooks, auth callbacks and BFF aggregation.

## Side Effects

- None yet.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
