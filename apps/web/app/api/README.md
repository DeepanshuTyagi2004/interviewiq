# API Routes (/api)

## Overview

Next.js route handlers. Only webhook stubs exist; auth is owned by the backend API app, so there is no `[...nextauth]`.

## Subdirectories & Boundaries

- [`webhooks/`](./webhooks/README.md).

## Invariants

- Do not add domain logic here.

## Side Effects

- None yet.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
