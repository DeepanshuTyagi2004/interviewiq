# Architecture

How the live interviewer runs one round. Paths are under `apps/ai-service/app/interviewer/` unless they say otherwise.

## The parts

| Part | File | Model? | Job |
| --- | --- | --- | --- |
| Worker and adapter | `worker.py`, `agent.py`, `lifecycle.py` | no | LiveKit session: speech-to-text (`build_stt`), voice (`voices.build_tts_for`), turn-taking (`agent.build_turn_handling`), hooks into the run (`InterviewerAgent.on_user_turn_completed`, `InterviewerAgent.llm_node`), the session's `error` and `close` events, the shutdown checkpoint, the round marker the dev watchdog reads (`lifecycle.mark_round_active`). |
| Run | `run.py` (`InterviewRun`, `RunDeps`) | no | Wires everything. Independent of LiveKit, so `simulate.py` drives the same object with text. |
| Conductor | `conductor.py` (`Conductor`) | no | The round's rules in plain code: walks the plan, times every item, keeps the proctor and conduct ledgers, counts asks, offers hints, routes the candidate's questions, validates the director's plan changes, and issues orders. Clock-injected, so every rule is unit-tested. |
| Talker | `talker.py` (`TalkerTurn`) | yes | One spoken turn: streams the model's text sentence by sentence, screens each sentence, runs the tool calls. |
| Tools | `tools.py` (`ToolExecutor`, `TOOLS`) | no | Executes the talker's tool calls against the conductor and the workspace, and narrows the tool list to what is valid now. |
| Director | `director.py` (`Director`), `brief.py` (`Brief`) | yes | A background model that reads the round and writes a brief: a goal, a next move, a read of the problem and the candidate's approach, plan changes, conduct and leak review. |
| Guards | `guard.py` (`LeakGuard`), `closing.py`, `predicates.py`, `said.py` | no | Sentence checks before speech, and the text predicates the conductor and talker share. |
| Addressed check | `addressed.py` | rules, then a model | Whether the candidate's words were for the interviewer, thinking aloud (Hindi-English muttering included: `is_hindi_self_talk`) or reading the problem. |
| Models | `llm.py` (`OpenRouterChat`, `FailoverChat`, `LLMBillingError`) | - | OpenRouter calls, per-role sticky routing, the director's fallback inside a total budget, billing errors told from blips. |
| Store | `store.py` (`MongoStore`, `MemoryStore`) | no | Writes the run, turns, briefs and evidence. |
| Trace | `trace.py`, `tracecheck.py` | no | Replays a stored round and runs the checks over it. |

## One turn

```text
candidate audio
   |
   v
speech-to-text (Sarvam realtime or Deepgram)             worker.build_stt
   |   each final segment: InterviewRun.on_user_transcript
   |     resets the dead-STT count; if the rules cannot place the words,
   |     starts the model addressed check early (_start_early_addressed, 1.2 s)
   v
turn detector + endpointing wait (0.5 s quick parts, 1.0 s long answers, 1.5 s working a problem)   agent.build_turn_handling, run._sync_endpointing
   |
   v
InterviewerAgent.on_user_turn_completed --> InterviewRun.on_user_text
   |   store the candidate turn; Conductor.on_candidate_turn (new evidence bumps evidence_rev);
   |   addressed check by rules (run._classify_addressed), reusing the early model answer
   |     when the words and volume are unchanged;
   |   route requests to the conductor (run._note_request): hint (or a "yes" to a hint offer),
   |     reveal, explain, change of problem, edit request, and the candidate's questions
   |     (Conductor.candidate_question -> one answer_question order per kind)
   v
InterviewerAgent.llm_node --> InterviewRun.reply --> _reply
   |   addressed gate (silent / one fixed check-in / normal)        run._addressed_gate
   |   conduct check and change decision, if needed                 run._check_conduct, run._decide_change
   |   orders = Conductor.speakable_orders()
   |   fixed lines said by the run, no model: warnings, the ending,
   |   the problem line alone, a check-in, a yield
   v
TalkerTurn.run (talker model, streamed)
   |   tools offered = ToolExecutor.allowed(...)   (TalkerTurn._tools_now; hashed into the turn's tools_hash)
   |   each sentence --> TalkerTurn._screen --> LeakGuard and the rules
   |   held until the tools ran: hint-like, "pulling it up" and coding-announcement sentences
   |   tool calls --> ToolExecutor.execute (refusals return a reason)
   |   their words since the last played turn answer the open question (conductor.answers): it is marked answered (said.mark_answered);
   |       an answered question no longer counts toward a loop, and its words may be used again later in the round
   |   a first sentence that restates them: dropped; its neutral acknowledgement is kept when a question follows (acknowledgement_of)
   |   all sentences blocked: a fill line (said.neutral; "neutral:question" when they asked something; the open question itself, once,
   |       when the turn was held back only for asking it again in the same words)
   |   blocked down to acknowledgements although it asked: one re-ask, no tools (REASK_ONE_QUESTION)
   |   a broken stream: what was said stays, an unterminated tail is dropped
   v
voice (Sarvam Bulbul or Deepgram Aura)  -->  candidate
   |
   v
InterviewRun._after_turn: store the turn (one retry), or for an empty reply record a cut-in
and leave its number as a gap; consume orders, note asks, sync endpointing, keep an owed answer
owed after a silent reply (OWED_SILENT_RETRIES), trigger the director, checkpoint
```

The voice reports what was really played (`InterviewRun.on_conversation_item`). A turn that never played is marked `spoken: false` (`_drop_unplayed`); a turn cut off keeps `heard` beside what was meant (`_cut_off`). An unplayed or cut-off turn takes its ask back (`Conductor.forget_ask`). A turn whose every sentence was blocked is stored with `spoken: false`.

A tick runs every second (`InterviewRun.tick`, `Conductor.tick`): the dead speech-to-text watch, endpointing, timers (half, converge, time up), the round ceiling, the away clock, silence nudges (60 s first while coding, `Rules.silence_coding_s`), hint offers (`Conductor.maybe_offer_hint`), re-ordering an `answer_question` that got no words (`ANSWER_GRACE_S`), promise notices. Proactive turns (`reply(None)`) come from there.

## The director loop

1. The conductor collects trigger reasons (`Conductor.triggers`: `item`, `flow`, `conduct`, `time`, `set_aside`, `turns` every `Rules.director_every_turns` candidate turns, `workspace`, `proctor`, `hold`). `InterviewRun._trigger_director` passes them to `Director.trigger` (nothing while the candidate is away or after a billing refusal).
2. `Director._loop` runs one request at a time; reasons that arrive meanwhile merge into the next run. `Director._pace` waits for the gap (`RunDeps.director_gap`; the worker passes `director.default_gap`): `MIN_GAP_S` (12 s) after the last start, `WORKSPACE_GAP_S` (25 s) for a workspace-only wake, 0 s for `URGENT_REASONS` (`item`, `flow`, `conduct`, `time`, `stale`, `set_aside`). Tests pass no gap and never sleep.
3. A run woken only by `turns` or `workspace` also waits for something worth reading (`InterviewRun._director_worth_running`): a candidate turn that carries content (`director.turn_carries_content`) or is new evidence (`gives_evidence`, even when placed as thinking aloud), a code change of 3+ lines or 120+ characters (`code_changed_meaningfully`), or a new board; or `STALE_RUN_S` (60 s) since the last run.
4. The request is laid out for the prompt cache: `[system, director_stable_text, director_transcript_text, volatile state]` (`prompts.director_messages`). The stable message is identical all round; the transcript is one JSON line per turn and its window moves only in blocks of `TRANSCRIPT_CHUNK` (40) once past `TRANSCRIPT_CAP` (120) (`transcript_start`); code goes in windowed (`workspace.window_code`). `prompts.director_payload` reads a request back as one dict. `InterviewRun.warm_director` sends the stable prefix once with `max_tokens=1` when the blueprint is loaded.
5. The director chat is `FailoverChat`: the primary with `INTERVIEWER_DIRECTOR_TIMEOUT_SECONDS` (15 s), then the fallback model only while `INTERVIEWER_DIRECTOR_TOTAL_BUDGET_SECONDS` (25 s) has at least `FailoverChat.MIN_FALLBACK_S` (3 s) left; never on a billing error. With sticky routing the first upstream provider that answers is kept for the round (`OpenRouterChat._routing_now`), unless `INTERVIEWER_DIRECTOR_PROVIDER_ORDER` pins one.
6. Failures: `Director._failed` asks again once for `RETRY_REASONS` (`item`, `flow`, `conduct`) and backs off after `BACKOFF_AFTER` (2) failures in a row: `BACKOFF_BASE_S` (30 s) doubling to `BACKOFF_CAP_S` (240 s); a billing error waits the cap. The run only notes a refused key (`_on_director_failure`) and never counts a director failure as a small-check failure.
7. Each run is stamped with `Conductor.candidate_turns` as its request is built (`Director.stamp`, `Director._loop`), so a run the pacing held is dated by what its request holds, not by when it was asked for (changed 2026-12-12). `InterviewRun._on_brief` checks the age first: a brief `STALE_BRIEF_TURNS` (2) or more candidate turns late is only recorded (summary and tone kept; its goal, move, signal and plan changes dropped, and the older brief's goal and move dropped with them, so the talker is shown no brief) and one fresh run is asked for, also when no brief existed yet. Otherwise `Conductor.apply_brief` validates plan changes (`_apply_change`) and records the problem signal. A brief for a part already left is stale and asks for one fresh run (`stale`). A brief that arrives while the candidate is away is stored at once and applied when they return.
8. The kept brief reaches the talker through `prompts.state_block`: goal, next move, tone, its age in candidate turns, and the candidate's current approach when `approach_viable` is `yes` or `no`.

The director never speaks. Its plan changes pass the same gates as the talker's moves (`may_leave_problem`, `can_advance`, the hint-first rule).

## Who decides what

| Decision | Owner | Where |
| --- | --- | --- |
| The candidate has finished speaking | library turn detector + a wait set by code | `agent.build_turn_handling`, `InterviewRun._sync_endpointing` |
| Whether the candidate interrupted the voice or only said "hmm" | library (`adaptive` mode) | `agent.interruption_options` |
| The words were for the interviewer | rules, then a fast model check (started early on the final transcript) | `addressed.classify_by_rules`, `addressed.is_hindi_self_talk`, `addressed.classify_by_model`, `InterviewRun._start_early_addressed`, `InterviewRun._addressed_gate` |
| What a candidate request or question is (hint, reveal, explain, change, process, presence, repeat, check code, pleasantry, clarify) | code (cue-word heuristics) | `InterviewRun._note_request`, `Conductor.on_*_request`, `Conductor.candidate_question`, `ANSWER_ORDERS` |
| A request for another problem: resist, change or end the coding | model, inside code limits | `change_decision.decide_change` within `Conductor.allowed_change_actions`; `fallback_action` on failure |
| Whether a remark is misconduct | regex, then a model check | `predicates.directed_abuse`, `predicates.maybe_conduct`, `InterviewRun._check_conduct` |
| Counting conduct and ending for it | code | `Conductor.on_conduct` |
| Proctor warnings and endings | code | `Conductor.on_proctor`, `Conductor._escalate`, `Conductor._away_tick` |
| What the interviewer says | talker model, screened by code | `TalkerTurn.run`, `TalkerTurn._screen`, `LeakGuard.check_sentence` |
| Which tools the model may call | code | `ToolExecutor.allowed` |
| Whether a tool call is applied | code | `ToolExecutor.execute` and its handlers |
| Whether an ask repeats one already made | code, per goal on a problem; per question in the problem's record | `Conductor._count_ask`, `_same_ask` (`answers`, `gives_evidence`, `evidence_rev`), `Conductor.repeat_limit`, `Conductor.ask_record` / `held_ask` (talker rule `question_loop`) |
| Offering a hint | code (the offer), the candidate (the yes) | `Conductor.maybe_offer_hint`, `accepts_hint_offer` |
| Leaving a problem | code | `Conductor.may_leave_problem` |
| How a problem is going (`strong`, `adequate`, `struggling`) | director model | `Brief.problem_signal` -> `Conductor.signals` |
| The candidate's current approach and whether it can work | director model | `Brief.approach`, `Brief.approach_viable` |
| Plan changes (move on, extend, swap...) | director proposes, code validates | `Conductor.apply_brief`, `Conductor._apply_change` |
| Whether the second problem is given | code, using the director's signal | `Conductor.will_skip_next_problem`, `Conductor.performance` |
| Timers, nudges, wrap-up, the 1.5x ceiling | code | `Conductor.tick`, `Rules` |
| Endings, warnings, the problem line, check-ins | code, fixed words from `lines.py` | `InterviewRun._reply` |
| Ending the round for a technical fault | code | `InterviewRun._end_technical` (see failure paths) |

## Tools by state

The talker model is offered only the tools that can succeed now. `InterviewRun._tools_for_turn` picks the base list for the part (`tools.tools_for`), and on every request `TalkerTurn._tools_now` narrows it with `ToolExecutor.allowed`:

- ended, or in the wrap-up: only `flag_conduct` and `log_turn`;
- candidate away from the screen: no `AWAY_REFUSED` tools;
- on a problem that may not be left (`Conductor.can_advance`, `Conductor.may_leave_problem`): no `next_item`, no `go_to`;
- problem already on screen: no `show_problem`, except when `next_item` is on the menu and the next item is a problem (a slot-to-slot move, whose order says "call next_item and then show_problem");
- `reveal` only after the candidate asked for constraints or format, and only for kinds not yet shown (a kind already shown gets an order to say so, with no call);
- `give_hint` only for the next ladder step, never in a turn that keeps the problem, and not while a hint offer is open (`Conductor.hint_offer_open`).

Every tool an order names must be on the menu in the state that order is given (`test_pack_lines_tools.py::test_every_tool_an_order_tells_the_model_to_call_is_on_the_menu_of_that_state`). `ToolExecutor.execute` still refuses a bad call with a reason (the backstop), and allows one move (`next_item`, `go_to`, `close_thread`) per turn. Tool calls the model writes as text are dropped from speech and, when they parse cleanly, run like native ones (see [invariants.md](invariants.md), row 1). Each stored interviewer turn carries `tools_hash`, a short hash of the first request's menu, so a live round can compare menu changes with cached tokens.

## Failure paths

| Failure | What the candidate hears | End reason |
| --- | --- | --- |
| Talker slow or erroring (timeout, 429, 5xx) | the fallback model raced after `INTERVIEWER_TALKER_TIMEOUT_SECONDS`; filler lines while it waits; the reply retried | `technical` only after `FAILURES_TO_END` (3) failed replies over `TECHNICAL_AFTER_S` (90 s) |
| Billing refusal (`LLMBillingError`) on the talker | `BILLING_END_LINE` at once (page: `BILLING_END_MESSAGE`); no retry, no fallback, no filler | `technical` |
| Director fails | nothing: the talker keeps the last brief; the director backs off | none |
| A small check (addressed, conduct, change decision) fails | nothing: rules or the persona's prior decide; the checks back off (`SMALL_CHECK_FAILURES`) | none |
| Voice session closes, or an unrecoverable error with no sign of life for 10 s | nothing (the voice is gone); the page gets the ending message | `technical` |
| Detected speech with no transcript for `STT_DEAD_AFTER_S` (45 s) | `STT_DEAD_LINE` | `technical` |
| Candidate leaves the room | nothing; after `CANDIDATE_GONE_S` (120 s) the round ends | `technical` |
| Worker redeploy or stop mid-round | nothing; a final checkpoint (`checkpoint_now`), and the next worker resumes from it | none |
| Dev servers in `INTERVIEWER_STOP_WHEN_DOWN` go down mid-round | nothing: the watchdog waits for the round to end (`lifecycle.round_active`) | none |
| A turn record fails to store | nothing: one retry after `APPEND_RETRY_S`, then a loud log | none |
| `finish()`: playout hangs, room gone, store fails | each step is bounded by `PLAYOUT_WAIT_S` (8 s) and caught; `finalize_run` and `api.end` are each tried on their own | as decided |

The API accepts only `completed`, `ended_by_interviewer`, `candidate_ended` and `technical` (`apps/api/src/services/liveSessions.ts`): every fault ends as `technical`.

## The conductor's state

All on `Conductor` unless noted. `Conductor.checkpoint()` lists what survives a restart; every attribute is in it or in the commented `EPHEMERAL` set of `test_conductor.py::test_every_conductor_attribute_is_checkpointed_or_listed_as_ephemeral`.

| State | Fields | Notes |
| --- | --- | --- |
| Plan items | `items` (`plan.Item`: `status`, `started_at`, `ended_at`, `max_seconds`, `hint_step`, `turns`, `coded`, `ended_by`...), `index`, `position`, `reserves`, `extensions`, `plan_changes` | One item per part or problem. |
| Orders | `orders` (`Order`: `kind`, `text`, `line`, `about`, `consumed`...) | What the talker must act on. `URGENT_ORDERS` are said at once; the rest wait for a pause. |
| Signals | `signals` | The director's latest read per problem. |
| Hints | `Item.hint_step`, `record_hint`, `offered_hints`, `hint_offer` | The ladder position, the steps offered, and the open offer (its time saved as an age). |
| Asks | `_ask_log`, `ask_record`, `ask_streak`, `asks_unanswered`, `last_ask`, `ask_item`, `ask_intent`, `evidence_rev`, `ask_rev`, `ask_cand` | Repeat counting per goal; `ask_record` holds each problem's asked questions (at most 8) and their ask turns. `repeat_limit()` is 2 on a problem, 3 elsewhere. `_ask_log` is per process. |
| Owed answer | `reply_owed`, `owed_text` | Restored into the run's `unanswered` after a restart. |
| Change asks | `change_requests`, `refusals`, `changes_round`, `gave_up_items`, `refusal_points`, `refusal_sentences` | Problem-change limits. |
| Promises | `promises`, `promise_asks`, `promise_done` | What the outline promised. |
| Ledgers | `proctor`, `full_violations`, `pastes`, `conduct`, `conduct_notes`, `warnings_given`, `away` | Integrity and conduct. Times in seconds. |
| Flow | `flow_log`, `dropped`, `move_on_not_before`, `threads_opened` | Moves tried, orders set aside. |
| Moments | `AGE_FIELDS`: `line_owed_at`, `line_said_at`, `process_asked_at`, `reveal_asked_at`, `last_code_at`, `last_candidate_at` | Saved as ages in seconds under `ages`, so a restore on another clock is right. |
| Not checkpointed | the `EPHEMERAL` set (constructor arguments, live audio state, `triggers`, `_ask_log`, the covered-scan position); `_moved_in_turn` (`ToolExecutor`) | Each with its reason in the test. |

The run's own checkpoint (`InterviewRun._checkpoint`, every turn) adds the history, summary, `seq`, `cut_ins` (last 200), the workspace mirror and the addressed state.

## What is written to Mongo

Collections in `store.py`. No scores in any of them.

| Collection | Written by | Holds |
| --- | --- | --- |
| `live_runs` | `MongoStore.start_run`, `save_checkpoint` (every turn), `finalize_run` | One doc per session: the conductor checkpoint, history, summary, seq, `cut_ins`, workspace mirror, addressed state, end reason. |
| `live_turns` | `append_turn`, `update_turn` | One doc per turn. Candidate: text, item, ask, addressed (with `early` when the early check answered). Interviewer: text, orders, decision, tool calls, `tools_hash`, `blocked`, `repaired`, `fixed`, timings, model, usage, provider. Later patches: `spoken: false`, `heard` and `cut_off`, voice timings. Empty interviewer turns are not stored (their number stays a gap; a cut-in entry goes to `cut_ins`). |
| `live_briefs` | `append_brief` | Each brief with its outcome, `triggers`, `stamp`, `latency_ms`, usage (with the upstream `provider`); or the error of a failed run. |
| `live_evidence` | `upsert_evidence` | Evidence notes per item and signal, from the briefs. |
| `worker_heartbeats` | `heartbeat.py` | Liveness, every 15 s. |

Account deletion calls `store.purge()` for the four `live_*` collections. After the round, evaluation runs record their own `usage` (`app/evaluation/graders.py`: `UsageMeter`, `MeteredChat`).
