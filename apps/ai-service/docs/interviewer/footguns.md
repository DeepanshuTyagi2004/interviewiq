# Footguns

Traps that have already cost a live round or a debugging day. Each one: the trap, what happens, what to do instead. Paths are under `app/interviewer/` unless they say otherwise.

## Fixing behaviour

### A rule added only to the prompt

- **Trap:** you fix a talker behaviour by adding a sentence to `prompts.py`.
- **What happens:** the talker model (DeepSeek v4.1 flash, reasoning off) ignores rules buried in its long system prompt and rarely calls optional tools. In 2026-10-17 replays it never called `go_to`, `skip_goal`, `open_thread` or `close_thread`, and followed a rule appended to the prompt 0 times in 6. The fix looks done and does not hold live.
- **Instead:** enforce it in code: conductor state, an order, the tool menu (`ToolExecutor.allowed`), or a sentence rule in `TalkerTurn._screen`. If the model must decide something, put the request close to the end of its messages, as `prompts.PATH_NOTE` and `talker.REASK_ONE_QUESTION` do. Treat any prompt line as a hint, not a guarantee.

### A guard regex written for the words of one trace

- **Trap:** a sentence slipped through, so you add a regex that matches exactly that sentence.
- **What happens:** the next round says it in other words. `closing.TOOL_LEAK` knew only `log_turn`'s argument cues, so `@@Calling tool: reveal "ok": true` and `"name": "reveal", "arguments": ...` went to the voice (03bc5a6f seq 38, 44).
- **Instead:** fix the state that let the sentence be wrong (the end order, the tool menu, the plan). If you still need a text backstop, match the shape class (`closing.text_tool_call_cue` matches markers, known tool names, underscore tool names, `reveal(`/`draw(` calls) and test several wordings, plus ordinary speech that must pass.

### A guard written broadly drops ordinary speech

- **Trap:** the opposite mistake: a guard predicate written wide "to be safe".
- **What happens:** the first `closing.announces_end` blocked "I'll stop you there for a second" and "take care of the null case" as endings; the first `text_tool_call_cue` cut speech about a dictionary (`"x": 5`). Every guard batch has dropped good speech before. A dropped sentence can leave a turn of bare acknowledgements, which then needs a fill or a re-ask.
- **Instead:** run every new predicate on a dozen ordinary sentences of the same phase and add them as negative tests (`test_closing.py::test_ordinary_mid_round_speech_does_not_announce_the_end_and_true_farewells_do`, `::test_only_real_tool_cues_cut_the_turn_not_json_talk`). After a guard change, read a rehearsal's `blocked` sentences.

### A check hidden behind an unrelated condition

- **Trap:** a gate is only checked on one branch.
- **What happens:** the think floor sat behind `not item.coded`, so a candidate who had typed any code could be moved off a problem at any time. Problem 1 was left at 460 s of a 540 s floor (03bc5a6f seq 93).
- **Instead:** put a rule where every path passes: `Conductor.may_leave_problem` is called by the tools, by `_apply_change` and by the run. Write the test for the path that skipped it.

### Two rules that together leave no way out

- **Trap:** adding a precondition to an exit ("a hint first") without checking it can always be met.
- **What happens:** the hint-before-struggle rule plus the proactive hint offer could make a problem with no ladder, a spent ladder or a declined offer unleavable (audit 2026-12-10).
- **Instead:** state when the precondition is void (`Conductor._apply_change` applies it only while a ladder step remains and none was offered) and test the way out (`test_conductor.py::test_a_problem_with_no_ladder_or_a_declined_offer_can_be_left_after_the_floor_without_a_hint`).

### A guard that blocks the model's goodbye with no other way to say it

- **Trap:** a guard drops the model's ending sentence (one warning per remark, no unordered ending) and assumes the round still ends well.
- **What happens:** the round ends with no ending said, or with it said twice. Running the tests on 2026-12-11 found the turn that ends on the candidate's own goodbye needed the run to say the fixed ending line, once.
- **Instead:** for every guard that can block a goodbye, name the path that still says the ending (the run's fixed line: `InterviewRun._goodbye_line`), and test it.

### Fixed lines the model also words itself

- **Trap:** a guard exempts "our own fixed line" by its text.
- **What happens:** the model can say a fixed line on its own. At 03bc5a6f seq 133 it said the `abuse_end` wording with no end order.
- **Instead:** decide by state, not by text. Rule `ending_unordered` blocks even the fixed ending line unless an ending is allowed. The run's own fixed lines are listed in the turn's `fixed` field, which the trace checks use to tell them apart.

### The model's flag arrives after its words

- **Trap:** you assume a tool call is known while its turn's text is being screened.
- **What happens:** the text streams first; `flag_conduct` comes after it. A guard that needs the flag would block a correct ending. The same holds for "let me pull those up": whether something went on the screen is known only after the tools ran.
- **Instead:** hold the sentence and decide at the end of the turn. `TalkerTurn` keeps a blocked fixed end line in `_held_end` and releases it once, only when the same turn flagged abuse; a `PULLS_UP` sentence waits in the held tail and stands only if a screen tool succeeded or one is held (queued) for this turn (`TalkerTurn._resolve_deferred`, since 2026-12-11).

### Tool calls written as text with no words

- **Trap:** you drop a tool-call sentence and think the turn is fine.
- **What happens:** the turn may now have no speech at all, so the candidate gets silence.
- **Instead:** keep the follow-up: a turn whose only text was a tool call gets one more no-tools request for its words (`SPEAK_AFTER_TOOLS`), and a clean text call is recovered and run if `ToolExecutor.valid_arguments` accepts it.

### A tool menu that hides a tool an order names

- **Trap:** narrowing the menu by state without reading the order texts given in that state.
- **What happens:** the slot-to-slot move order says "call next_item and then show_problem", while the menu dropped `show_problem` because a problem was on screen. The model cannot follow the order (audit 2026-12-10).
- **Instead:** when you drop a tool from a state, check every order of that state. `test_pack_lines_tools.py::test_every_tool_an_order_tells_the_model_to_call_is_on_the_menu_of_that_state` does this for the states it builds: add yours.

### A tool-menu bug fails open

- **Trap:** an exception inside `ToolExecutor._allowed`.
- **What happens:** `ToolExecutor.allowed` catches it and returns every tool, so the bug looks like old behaviour, not an error.
- **Instead:** test the menu for each state you change (`test_talker.py::test_the_tools_offered_follow_the_plans_state_each_request`).

### Applying a late brief before checking its age

- **Trap:** applying the director's brief, then deciding whether it was too late to keep.
- **What happens:** by then its problem signal and plan changes are already in the conductor. A stale "struggling" could still end a problem although the newer read was kept (audit 2026-12-10).
- **Instead:** check the age first. `InterviewRun._on_brief` records a brief `STALE_BRIEF_TURNS` late and applies nothing that changes the plan or the signals. It also takes the older brief's goal and move down (that brief is older still) and never installs a late brief because none exists. Count the age from when the request was built, not from when the run was asked for: the pacing can hold a run, and its request then holds the turns spoken meanwhile.

### Two back-off mechanisms for one failure

- **Trap:** adding a back-off in the caller for a failure the callee already paces.
- **What happens:** the run counted director failures as small-check failures, so a director outage also paused the addressed, conduct and change checks, and the director waited twice.
- **Instead:** one owner per failure. The director's pacing lives in `Director._failed`; the small checks own `SMALL_CHECK_FAILURES`; `InterviewRun._on_director_failure` only notes a refused key.

## Cost and caching

### Volatile fields before stable ones

- **Trap:** a request whose first message starts with the position, the clock or the latest turn.
- **What happens:** a provider's prompt cache needs a byte-identical prefix. 03bc5a6f's director put volatile fields before ~12.5k tokens that never change in a round, and only 53 % of its prompt tokens were cached.
- **Instead:** stable content first, volatile last: `prompts.director_messages` is system, `director_stable_text`, transcript, state. Keep JSON deterministic (`_stable_json`: sorted keys). If you add a director input, put it in the volatile message unless it is fixed for the whole round.

### A sliding window defeats prefix caching

- **Trap:** keeping "the last N turns" (the director's old `transcript[-120:]`, the talker's old `history[-MAX_HISTORY:]`).
- **What happens:** once past N, the first byte changes on every request and the cache misses every time.
- **Instead:** trim in blocks: `prompts.transcript_start` (the director) and `InterviewRun._talker_history` (the talker) drop a whole block at once, so the prefix holds between trims.

### A tool menu that changes every turn

- **Trap:** assuming the narrowed tool list costs nothing.
- **What happens:** the tool list is part of the request prefix; a menu that changes between turns may cost cache hits. Unmeasured.
- **Instead:** read `tools_hash` beside each turn's cached tokens after a live round before you narrow the menu further.

### One reasoning setting for two jobs

- **Trap:** reusing a setting because it "already exists".
- **What happens:** the graders read `INTERVIEWER_DIRECTOR_REASONING`, so lowering the director's reasoning for latency would also have changed grading.
- **Instead:** one setting per job: `EVALUATION_REASONING` for the graders, `INTERVIEWER_DIRECTOR_REASONING` for the director (default `low` since 2026-12-10).

## Measuring

### A check that exists but is never printed

- **Trap:** you add a check to `tracecheck.py` and assume someone sees it.
- **What happens:** before 2026-12-10, `python -m app.interviewer.trace` printed the timeline but never ran the checks. `tool_call_spoken` existed and nobody saw that it missed seq 38 and 44.
- **Instead:** add the check to `CHECKS`. `trace.py` prints a FINDINGS section and exits 1 on any fail (2 on a file that is not a run record). If the check needs a record field, carry it in `trace.session_record` (live) and `scripts/rehearse_flow.py` `ITEM_FIELDS` / `record_of` (rehearsals), or the check is silently off.

### A check that counts stored turns goes blind when they stop being stored

- **Trap:** changing what the run stores without reading the checks that count it.
- **What happens:** `cut_in_streak` counted empty interrupted turns; when `InterviewRun._empty_turn` stopped storing them, the check found nothing on new records although cut-ins went on (round 1 of 2026-12-10).
- **Instead:** keep a light record of what you stop storing and point the check at it: the run now keeps `cut_ins` on the run record and the checkpoint, and `cut_in_streak` reads both forms. Grep `tracecheck.py` for any field or turn kind you change.

### A check noisier than the defect

- **Trap:** trusting a check's count across many rounds.
- **What happens:** in the audit of 20 stored rounds, about 9 of ~25 `candidate_question_unanswered` flags were the check's own noise (an answer given through an order or a tool did not count).
- **Instead:** read a sample of a check's findings before you act on its totals, and fix the check (`_answer_route`) when it is wrong.

### Measuring latency from the wrong start

- **Trap:** reading `end_to_first_token_ms` on an interviewer-initiated turn.
- **What happens:** it was measured from the candidate's last turn, so a window-switch warning looked 10.6 s slow (03bc5a6f seq 65). It was not slow.
- **Instead:** a turn the interviewer starts has no candidate end-of-speech. `_after_turn` stores the field only for replies (`_entered_ms` set).

### Reading placeholder-looking text as a bug in our code

- **Trap:** a candidate turn stored as `ignored` looks like a placeholder we wrote.
- **What happens:** it is the speech-to-text's own output for a noise it chose not to transcribe (03bc5a6f seq 11). Chasing it in our code wastes time.
- **Instead:** treat it as a microphone or recognition signal. The check `candidate_text_placeholder` warns on it.

### Counting turns the candidate never heard

- **Trap:** reading a transcript as what the candidate heard.
- **What happens:** many interviewer turns were generated and never played (`spoken: false`) or cut off (`heard`). At 03bc5a6f seq 115-127, three of the four repeated questions never played.
- **Instead:** check `spoken` and `heard` before you call something a repeat the candidate suffered. `same_question_repeated` and `third_reask` now skip never-played turns.

### Milliseconds and seconds

- **Trap:** storing a browser time beside a server time.
- **What happens:** the browser stamps proctor events with `Date.now()` (milliseconds); the conduct ledger is in seconds. The ledgers disagreed by a factor of 1000 (03bc5a6f).
- **Instead:** convert at the edge with `run.epoch_seconds` (anything over 1e11 is read as milliseconds). Name units in field names when you add one (`_ms`, `_s`).

## Tests and timing

### Hard-wired real-time gaps

- **Trap:** a `sleep` or minimum gap inside the run, set to a real value.
- **What happens:** every test and text simulation sleeps for real seconds.
- **Instead:** inject it. `RunDeps.director_gap` is `None` by default (no gap) and only the worker passes `director.default_gap`; `RunDeps.voice_debounce_s` and `append_retry_s` are 0 in tests. Do the same for any new wait.

### A fake model that calls tools off the menu

- **Trap:** a scripted talker in a replay that replays every recorded tool call.
- **What happens:** the replay then calls tools the current menu no longer offers (`next_item` before the think floor) and "finds" defects the live model could not make, or hides the menu's effect.
- **Instead:** a fake talker calls only the tools in the `tools` it was offered on that request (`tests/interviewer/replay_03bc.py`).

### "It compiles" is not "it works"

- **Trap:** reporting a change as done after `py_compile`, or after running a test body by hand as a "quick check".
- **What happens:** nothing real ran. A hand-run test body skips fixtures and setup and proves little; several suites already had known failures (in `test_live2.py`, `test_lines.py` and `test_conductor.py`, from before 2026-12-10), and they were fixed before the 2026-12-11 run (ai-service full suite `3487 passed, 14 skipped`).
- **Instead:** say exactly what ran and what did not. The owner runs pytest himself; offer the command ([change-checklist.md](change-checklist.md#commands)).

### The coding silence limit moved

- **Trap:** reasoning from the old 120 s first check-in while coding (old traces, old notes).
- **What happens:** since commit 9647a8a the first silence check-in while coding comes at 60 s (`Rules.silence_coding_s`), then 90 s, then every 120 s. A trace read against 120 s looks like the interviewer nudging too early.
- **Instead:** read the value in `conductor.py` `Rules`, not from memory.

### A shared test fixture that misses the state a new guard reads

- **Trap:** adding a guard that reads a new field of the conductor or run state without adding that field to the shared test fixture (`make()` in `test_conductor.py`, `test_run.py`, `test_talker.py`).
- **What happens:** dozens of tests fail for one cause, and the failures look like many separate defects.
- **Instead:** when a guard reads new state, give `make()` a default for it first, then read the remaining failures.

### A real-clock timing test can flake

- **Trap:** reading one failure of a test that races real time (`test_talker.py::test_a_slow_first_model_is_raced_by_the_fallback_and_the_candidate_hears_a_filler_then_a_recovery_line`) as a regression.
- **What happens:** under load the race resolves differently and the test fails with no code change.
- **Instead:** re-run it alone before chasing it; for a new timing test, inject the clock or the wait (see "Hard-wired real-time gaps").

### Hard-coded versions and round lengths in tests

- **Trap:** a test that asserts a literal version string (`"eval2"`) or a fixed round length (45).
- **What happens:** the next version bump or length change fails it for no behavioural reason.
- **Instead:** assert against the exported constant (for example `EVAL_VERSION` from `app/evaluation/weights.py`).

## Turn-taking

### Dynamic endpointing learns thinking pauses

- **Trap:** switching endpointing to `dynamic` to adapt to each speaker.
- **What happens:** it learned a candidate's thinking silences as pauses inside a sentence and raised the short wait to the ceiling; every later reply came a whole ceiling late (comment above `ENDPOINTING_MAX_DELAY_S` in `agent.py`).
- **Instead:** keep `fixed` and change the wait by phase (`InterviewRun._sync_endpointing`).

### Interruption mode left to the library

- **Trap:** assuming backchannels ("hmm", "okay") do not cut the voice.
- **What happens:** livekit-agents picks the adaptive check by itself only on LiveKit Cloud or in dev mode; a production worker gets plain voice activity, which cuts the voice on every cough. Adaptive also needs LiveKit inference credentials and silently falls back to voice activity without them.
- **Instead:** set `INTERVIEWER_INTERRUPTION_MODE` explicitly and confirm in the worker log which mode actually ran.

## Environments

### `uvicorn --reload` and in-flight prep runs

- **Trap:** editing a `.py` file under `apps/ai-service` while `pnpm dev` runs.
- **What happens:** the HTTP service runs under `uvicorn --reload`; it restarts and cuts any prep run in flight. Those runs stay `running` until `blueprint.store.recover_interrupted_runs` or the API's reconcile timeout cleans them up. The worker does not reload at all: it keeps running the old code until restarted.
- **Instead:** never edit service `.py` files while prep runs are in flight. Restart the worker after editing `app/interviewer/` (check it has no live job first).

### Two workers named `interviewer`

- **Trap:** testing a fix "live" with the local worker running.
- **What happens:** the local worker and the deployed one on LiveKit Cloud both register as `interviewer` (`INTERVIEWER_AGENT_NAME`) on the same LiveKit project, and the API dispatches by its `LIVEKIT_AGENT_NAME` (`apps/api/src/config.ts`, default `interviewer`). Either worker may take a job, so you may be watching the old deployed code, or a local worker may take a real candidate's round.
- **Instead:** for a local stack set `INTERVIEWER_AGENT_NAME=interviewer-dev` in `apps/ai-service/.env` and `LIVEKIT_AGENT_NAME=interviewer-dev` in `apps/api/.env` (owner action; not yet done). Before a live check, confirm from the worker's log which worker took the session.

### Shared databases

- **Trap:** treating a local round as throwaway.
- **What happens:** local and deployed share the same Supabase Postgres and Atlas databases. A local session writes the same `live_*` collections and marks problems seen for a real account.
- **Instead:** use a test account for local rounds, and never start a real session without the owner.

### Deployed settings live in LiveKit, not Render

- **Trap:** changing a worker setting in Render or in `.env` and expecting the deployed worker to change.
- **What happens:** the deployed worker reads LiveKit Cloud agent secrets. Render's environment reaches only the HTTP service; `.env` reaches only local processes.
- **Instead:** see [tuning.md](tuning.md#where-values-live).

### Output caps from an old provider

- **Trap:** a token cap sized for one provider applied to another.
- **What happens:** A 3500-token cap was sized for Groq's free-tier ledger. Applied to OpenRouter, every playbook reply (6-8k tokens) was cut off, no JSON could be salvaged and prep failed (2026-12-10, the prep of session 03bc5a6f).
- **Instead:** size caps per model (`BLUEPRINT_OPENROUTER_MAX_OUTPUT_TOKENS`, 12000). When you change a model or provider, check every cap and timeout on its path.

### A hand-maintained checkpoint field list

- **Trap:** adding conductor state and assuming a restarted run keeps it, or keeping a list of "not checkpointed" fields by hand.
- **What happens:** `line_owed_at`, `line_said_at`, `process_asked_at`, `reveal_asked_at`, `outline_said` and others were saved nowhere; a restored round said its outline again. Moments saved as clock values were wrong on a new process with another clock origin.
- **Instead:** every `Conductor` attribute goes in `checkpoint()` and `restore()` (a moment as an age, `AGE_FIELDS`) or in the commented `EPHEMERAL` set of `test_conductor.py::test_every_conductor_attribute_is_checkpointed_or_listed_as_ephemeral`, which fails on any attribute in neither. Run state outside the conductor (the run's `cut_ins`, the owed answer) is restored in `InterviewRun` from the saved run.
