# interviewer

## Overview

The live interviewer (Module 03; spec `docs/superpowers/specs/2026-10-08-live-interviewer-design.md`): a LiveKit Agents worker that runs a prepared blueprint by voice. `InterviewRun` wires the conductor (rules in plain code, no LLM), the talker (streamed spoken turns with tool calls on OpenRouter), the director (a background LLM that writes briefs), the shared workspace and the store. It is independent of LiveKit, so `simulate.py` can drive it as text. Prompts and speech text are PRODUCT IP drafts for owner review; round rules come from `app/rounds`.

## Interface

- Entry: `worker.py` (`python -m app.interviewer.worker dev|start`, `entrypoint()`, agent name from `INTERVIEWER_AGENT_NAME`); `agent.py` (`InterviewerAgent`, `LiveKitSpeaker`); `run.py` (`InterviewRun`).
- Rules and turns: `conductor.py` (`Conductor`), `talker.py`, `director.py` (`Director`), `brief.py` (`Brief`), `plan.py` (`build_items`, `problem_payload`), `tools.py` (`ToolExecutor`, `tools_for()`), `prompts.py`, `lines.py` (`LinePicker`), `said.py`, `fillers.py`.
- Decisions: `change_decision.py` (`decide_change()`, `fallback_action()`), `addressed.py` (talk-to-me versus thinking aloud), `closing.py` (farewell and wrap-up detection), `predicates.py`, `loudness.py` (`CandidateLoudness`), `keyterms.py` (`stt_keyterms()`).
- Guard and checks: `guard.py` (leak guard, `Verdict`), `tracecheck.py` (trace checks over a run record), `trace.py` (`python -m app.interviewer.trace <session_id>`).
- Workspace: `protocol.py` (`PROTOCOL_VERSION`, topics, message models), `workspace.py` (`WorkspaceBridge`), `activity.py` (`ActivityTracker`), `digest.py`.
- Infra: `llm.py` (`OpenRouterChat`, `FailoverChat`, `build_chats()`), `api_client.py` (`ApiClient`), `store.py` (`MongoStore`, `MemoryStore`), `voices.py` (`build_tts()`), `heartbeat.py`, `lifecycle.py`, `persona.py`, `simulate.py` (`simulate()`), `judge.py`, `judge_prompt.py`.

## Invariants

- The leak guard checks each sentence before it is spoken and every code insert before it is sent; the interviewer never names topics, difficulty or answer keys, and never says a duration or minutes aloud.
- The conductor times every item and validates the director's plan changes; the round length and each part's timebox are guidance, capped by a 1.5x ceiling of the session length.
- A request for a different problem is decided by `decide_change()` inside hard limits in code (at most one change per round; `REFUSAL_CEILING` = 3 refusals per problem).
- The addressed check mode is the `ADDRESSED_CHECK` setting (off, shadow, on; default on); a missing microphone track means unknown volume, never an error.
- `protocol.py` mirrors `apps/web/features/interview-live/protocol/messages.ts`; both sides test against `packages/contracts/live-workspace.examples.json`.
- Exactly one worker per host (`single_instance()`); the worker needs `LIVEKIT_*`, `OPENROUTER_API_KEY`, `MONGODB_URL`, `API_BASE_URL` and `INTERNAL_API_KEY`, plus `SARVAM_API_KEY` and/or `DEEPGRAM_API_KEY` depending on the providers chosen (`missing_live_settings()`).
- The store holds no scores; account deletion calls `purge()`.

## Side Effects

- LiveKit room connection, speech-to-text and text-to-speech from Sarvam or Deepgram (`INTERVIEWER_STT_PROVIDER` and `INTERVIEWER_TTS_PROVIDER`, both default `sarvam`), OpenRouter LLM calls for talker, director and checks.
- Calls the API for the round's context and the session end (`ApiClient`, retried).
- Writes `live_runs`, `live_turns`, `live_briefs`, `live_evidence` and the `worker_heartbeats` document (every 15 s) in MongoDB.
- Lock and ready files on the host (`lock_path()`, `ready_path()`); a watchdog can stop the worker when servers listed in `INTERVIEWER_STOP_WHEN_DOWN` go away.

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
