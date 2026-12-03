# Razorpay Webhook Route

## Overview

Route handler `POST /api/webhooks/razorpay`. A stub that returns `{ received: true }`; the code has a TODO to verify the Razorpay signature and handle events.

## Interface

- `route.ts`: `POST(_req: NextRequest)`.

## Invariants

- Must verify the provider signature before acting on any event once implemented.
- Always answers JSON `{ received: true }` today.
- Billing logic: stop and ask the owner before implementing.

## Side Effects

- None yet.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
