# interviewer

## Overview

The live interviewer (Module 03; spec `docs/superpowers/specs/2026-10-08-live-interviewer-design.md`): a LiveKit Agents worker that runs a prepared blueprint by voice. `InterviewRun` wires the conductor (rules in plain code, no LLM), the talker (streamed spoken turns with tool calls on OpenRouter), the director (a background LLM that writes briefs), the shared workspace and the store. It is independent of LiveKit, so `simulate.py` can drive it as text. Prompts and speech text are PRODUCT IP drafts for owner review; round rules come from `app/rounds`.

## Interface

- Entry: `worker.py` (`python -m app.interviewer.worker dev|start`, `entrypoint()`, agent name from `INTERVIEWER_AGENT_NAME`); `agent.py` (`InterviewerAgent`, `LiveKitSpeaker`); `run.py` (`InterviewRun`).
- Rules and turns: `conductor.py` (`Conductor`), `talker.py`, `director.py` (`Director`), `brief.py` (`Brief`), `plan.py` (`build_items`, `problem_payload`), `tools.py` (`ToolExecutor`, `tools_for()`), `prompts.py`, `lines.py` (`LinePicker`), `said.py`, `fillers.py`.
- Decisions: `change_decision.py` (`decide_change()`, `fallback_action()`), `addressed.py` (talk-to-me versus thinking aloud), `closing.py` (farewell and wrap-up detection), `predicates.py`, `loudness.py` (`CandidateLoudness`), `keyterms.py` (`stt_keyterms()`).
- Guard and checks: `guard.py` (leak guard, `Verdict`), `tracecheck.py` (trace checks over a run record), `trace.py` (`python -m app.interviewer.trace <session_id>`).
- Workspace: `protocol.py` (`PROTOCOL_VERSION`, topics, message models), `workspace.py` (`WorkspaceBridge`), `activity.py` (`ActivityTracker`), `digest.py`.
- Infra: `llm.py` (`OpenRouterChat`, `FailoverChat`, `build_chats()`), `api_client.py` (`ApiClient`), `store.py` (`MongoStore`, `MemoryStore`), `voices.py` (`build_tts()`, `build_voice()`, `preferences_of()`), `voice_cache.py` (`VoiceCache`, fixed wordings replayed from disk, off by default), `cost.py` (`CostMeter`, `Prices`, the per-round cost record), `heartbeat.py`, `lifecycle.py`, `persona.py`, `simulate.py` (`simulate()`), `judge.py`, `judge_prompt.py`.

## Invariants

- The leak guard checks each sentence before it is spoken and every code insert before it is sent; the interviewer never names topics, difficulty or answer keys, and never says a duration or minutes aloud.
- The conductor times every item and validates the director's plan changes; the round length and each part's timebox are guidance, capped by a 1.5x ceiling of the session length.
- A request for a different problem is decided by `decide_change()` inside hard limits in code (at most one change per round; `REFUSAL_CEILING` = 3 refusals per problem).
- The addressed check mode is the `ADDRESSED_CHECK` setting (off, shadow, on; default on); a missing microphone track means unknown volume, never an error.
- `protocol.py` mirrors `apps/web/features/interview-live/protocol/messages.ts`; both sides test against `packages/contracts/live-workspace.examples.json`.
- Exactly one worker per host (`single_instance()`); the worker needs `LIVEKIT_*`, `OPENROUTER_API_KEY`, `MONGODB_URL`, `API_BASE_URL` and `INTERNAL_API_KEY`, plus `SARVAM_API_KEY` and/or `DEEPGRAM_API_KEY` depending on the providers chosen (`missing_live_settings()`).
- The store holds no scores; account deletion calls `purge()`.
- Only speech reaches the voice: a tool call written as text is dropped (and run only if it parses cleanly and its arguments fit the schema); the round is said to end only on an end, closing or wrap-up order, or in the candidate's questions or wrap-up (`ToolExecutor.end_allowed`); conduct ends a round only through `Conductor.on_conduct`.
- The talker is offered only the tools valid now (`ToolExecutor.allowed`) and makes one move per turn; `reveal` only after the candidate asked for the constraints or the format.
- One think floor for every way off a problem (`Conductor.may_leave_problem`): only a give-up, time-up, pending wrap-up or a `strong` director signal frees it earlier. A struggle move-on needs a hint first, and a move-on order carries its true reason.
- On a problem the same ask is never made a third time (`Conductor.repeat_limit`); a question about how the interview works is answered (`answer_question`); the outline names only parts the plan still has; the problem line is said once and before any check-in (`Conductor.line_hold`).
- On a problem asks count per goal (new evidence resets them); every candidate question gets an `answer_question` order by kind (`ANSWER_ORDERS`) and stays owed until answered; the conductor offers a hint after two unanswered asks past the think floor (`Conductor.maybe_offer_hint`).
- Director runs are spaced by `director.default_gap` (the worker passes it; tests pass none), wait for something worth reading or 60 s, and back off on their own after failures (`Director._failed`). A brief two or more candidate turns late applies nothing. The director's request keeps a stable prefix (`prompts.director_messages`) and its fallback runs only inside `INTERVIEWER_DIRECTOR_TOTAL_BUDGET_SECONDS`.
- The endpointing wait is longer while a problem is current (`InterviewRun._sync_endpointing`). Empty interviewer turns are not stored (their number stays a gap; a cut-in is kept in `cut_ins`); ledger times are epoch seconds; every `Conductor` attribute is checkpointed or listed as ephemeral in `test_conductor.py`.
- Every fault ends the round as `technical`: a voice session `error`/`close` (10 s debounce), dead speech-to-text, a billing refusal (`llm.LLMBillingError`: no retry, no failover, `BILLING_END_LINE`). `finish()` always finalizes the run and tells the API. Candidate code reaches models windowed (`workspace.window_code`) and as data.

## Side Effects

- LiveKit room connection, speech-to-text and text-to-speech from Sarvam or Deepgram (`INTERVIEWER_STT_PROVIDER` and `INTERVIEWER_TTS_PROVIDER`, both default `sarvam`), OpenRouter LLM calls for talker, director and checks.
- Calls the API for the round's context and the session end (`ApiClient`, retried).
- Writes `live_runs`, `live_turns`, `live_briefs`, `live_evidence` and the `worker_heartbeats` document (every 15 s) in MongoDB.
- Lock, ready and round-marker files on the host (`lock_path()`, `ready_path()`, `lifecycle.mark_round_active`); a watchdog can stop the worker when servers listed in `INTERVIEWER_STOP_WHEN_DOWN` go away, never while a round is active.
- The worker registers as `INTERVIEWER_AGENT_NAME`, and the API dispatches to its `LIVEKIT_AGENT_NAME`: a local stack should use `interviewer-dev` on both sides.

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test` (last run 2026-12-11: `3487 passed, 14 skipped`; see `docs/interviewer/audits/2026-12-10-audit.md`)
- Offline trace check of a saved record (no Mongo, no network; exit 1 on any fail): `.venv/bin/python -m app.interviewer.trace --file tests/interviewer/fixtures/live_03bc5a6f.json --findings-only`

## Docs

- `docs/interviewer/` (from `apps/ai-service`): architecture, invariants, footguns, change checklists, regression harness, tuning, the incident log and audits. Start at `docs/interviewer/README.md`; agent rules are in `CLAUDE.md` here.
