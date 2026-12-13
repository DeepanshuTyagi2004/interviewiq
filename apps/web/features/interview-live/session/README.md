# interview-live/session

## Overview

The `LiveSession` seam between the room UI and the live connection. `LiveKitLiveSession` is the real LiveKit implementation; `MockLiveSession` and `ScriptedLiveSession` are local-dev and test fakes. `LiveSessionProvider` owns the room state machine, transcript and End flow.

## Interface

- `types.ts`: `LiveSession` interface (connect, disconnect, send, sendBytes, onMessage, onBoardRestore, onTranscript, onAgentState, onConnectionChange, getLocalStream, setMicEnabled, setCameraEnabled), `ConnState`, `AgentState`, `BytesKind`.
- `LiveKitLiveSession` (`AGENT_WAIT_MS` 15000), `MockLiveSession`, `ScriptedLiveSession`.
- `LiveSessionProvider`, `useLiveSession` (also re-exported from `useLiveSession.ts`), `END_FALLBACK_MS` 12000.
- `machine.ts`: `initialMachine`, `transition`, `LiveState`, `LiveEvent`, `LiveContext`. `mockMode.ts`: `isMockMode`. `transcript.ts`: `applySegment`, `systemNote`. `script.ts`: demo script data.
- Hooks: `useInterviewerPresence` (`ABSENT_NOTICE_MS` 10000, `NUDGE_EVERY_MS` 30000), `useWarmInterviewer`, `useInterviewerReadiness`.

## Invariants

- `ended` is terminal; `ERROR` from any state goes to `error` and may carry a `message` (kept as `errorMessage`), the reason the room shows. Flow: prejoin, checks, connecting, live, reconnecting, ending, ended.
- Candidate End sends `session.end_request` and starts a 12 s local fallback; entering `ended` disconnects, stops screen share and exits fullscreen. Mock mode never calls the API end.
- `applySegment` updates by id and a final segment ignores later interim updates.
- `connect` throws only when `goLive` returns no url/token or the room connect fails; mic and audio failures are swallowed.
- Mock mode is on only outside production with `NEXT_PUBLIC_LIVE_MOCK === '1'`, and always reports ready.
- `useWarmInterviewer` calls `warmLive` at most once per mount.

## Side Effects

- Network via `goLive`, `endLive`, `warmLive` and polling `getLiveReadiness` (from `features/interview`).
- LiveKit room, text and byte streams on the `workspace` topics, remote audio attach.
- `getUserMedia`, `document.exitFullscreen`, timers (15 s agent wait, 12 s end fallback, 10 s / 30 s presence).

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
