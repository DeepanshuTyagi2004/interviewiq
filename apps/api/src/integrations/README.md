# integrations

## Overview

Adapters to external systems: the AI service, GitHub, LeetCode, other coding platforms, and LiveKit.

## Interface

- `livekit.ts`: `LiveKitTokenService` (`roomName(sessionId)` as `interview-{sessionId}`, `livekitUrl`, `mintCandidateToken`), `LiveKitRoomAdmin` (`dispatchAgent`, `hasAgent`, `hasDispatch`), `AgentRooms`, `INTERVIEWER_AGENT` ("interviewer"), `ROOM_EMPTY_TIMEOUT_SECONDS` (20 min).
- Children: [aiService](./aiService/README.md), [github](./github/README.md), [leetcode](./leetcode/README.md), [platforms](./platforms/README.md).

## Invariants

- Candidate token: 1 h TTL, identity is the candidate id, room-join grant for that session's room only. Admin calls use a 10 min server token.
- `dispatchAgent` creates the room (errors swallowed) and then the agent dispatch; a 404 on participant list means no room yet.

## Side Effects

- Twirp calls to LiveKit (CreateRoom, CreateDispatch, ListParticipants, ListDispatch); nothing stored locally.

## Verification

- Run: `pnpm --filter @interviewiq/api test` (vitest run)
