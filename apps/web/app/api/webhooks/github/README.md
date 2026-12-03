# GitHub Webhook Route

## Overview

Route handler `POST /api/webhooks/github`. A stub that returns `{ received: true }`; the code has a TODO to verify the GitHub signature and handle events.

## Interface

- `route.ts`: `POST(_req: NextRequest)`.

## Invariants

- Must verify the provider signature before acting on any event once implemented.
- Always answers JSON `{ received: true }` today.

## Side Effects

- None yet.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
