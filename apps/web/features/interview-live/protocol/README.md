# interview-live/protocol

## Overview

`messages.ts` is the Zod source of the `workspace` text-stream contract (protocol v1) between the browser and the interviewer agent.

## Interface

- Constants: `PROTOCOL_VERSION`, `WORKSPACE_TOPIC`, `BYTE_TOPICS`, `ACTIVITY_MAX_EVENTS` (60).
- Schemas and unions: `AgentMessage`, `WebMessage`, `WorkspaceMessage`, `ActivityBatch`, `TypingWindow`, `RoomState`, `ProctorEventMessage`, and the per-message schemas.
- Functions: `parseAgentMessage`, `newMessageId`, `stampWeb`, `stampAgent`, `workspaceJsonSchema`; lists `AGENT_MESSAGE_TYPES`, `WEB_MESSAGE_TYPES`.

## Invariants

- Every message carries `v: 1` and an `id` of 1 to 64 characters.
- `parseAgentMessage` returns null for bad JSON, wrong version or an unknown type; it never throws.
- Size caps: 60 events per activity batch, 40 board elements, 20 restore cards, 100000 code chars.
- Mirrors the AI service's Pydantic models; the JSON schema is generated to `packages/contracts/live-workspace.schema.json`.

## Side Effects

- None; `newMessageId` uses a module counter and `Date.now()`.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
