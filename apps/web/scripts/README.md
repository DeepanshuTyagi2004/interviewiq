# scripts

## Overview

Two code-generation scripts, run with `tsx`.

## Interface

- `generate-types.ts` (`pnpm --filter @interviewiq/web generate:types`): runs `openapi-typescript` on `packages/contracts/openapi.yaml` and writes `lib/api-client/generated/schema.d.ts` with a "do not edit" header.
- `generate-live-schema.ts` (`pnpm --filter @interviewiq/web generate:live-schema`): serialises `workspaceJsonSchema()` from `features/interview-live/protocol/messages` to `packages/contracts/live-workspace.schema.json`.
- Neither exports anything.

## Invariants

- The OpenAPI contract is the only source of API DTO types; the live-workspace JSON schema is derived from the Zod protocol, so regenerate rather than edit it.
- The header comment in `generate-types.ts` names `pnpm contracts:types`. That is the root-level script (`pnpm --filter @interviewiq/web generate:types`); inside `apps/web` run `pnpm generate:types`.

## Side Effects

- Read the contract and write the generated files; log a line on success; `generate-types.ts` exits 1 on error. No network.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
