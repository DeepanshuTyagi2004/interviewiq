# Change checklists

One checklist per common change. Every step that costs money or touches real data is marked **owner-run**: do not run it unless the owner asks.

## Commands

All from `apps/ai-service`.

Offline, free, safe to run any time (no Mongo, no network):

```bash
# The 03bc5a6f round: a bad round, so it exits 1. Compare the FINDINGS with the baseline below.
.venv/bin/python -m app.interviewer.trace --file tests/interviewer/fixtures/live_03bc5a6f.json --findings-only

# The scripted rehearsals
for f in tests/interviewer/fixtures/rehearsals/rh9_*.json; do
  .venv/bin/python -m app.interviewer.trace --file "$f" --findings-only
done

# Syntax only (this is not a test run)
.venv/bin/python -m py_compile app/interviewer/<file>.py
```

Exit status: 0 clean, 1 any `fail`, 2 a file that is not a run record.

Baseline, re-run on 2026-12-11 with the round-2 fixes in the tree:

| Fixture | FINDINGS |
| --- | --- |
| `live_03bc5a6f.json` | 11 fail, 5 other (16): `director_overrun` 5 and 17 (warn), `outline_not_in_plan` 10, `candidate_text_placeholder` 11 (warn), `checkin_before_problem_line` 12, `tool_call_spoken` 38 and 44, `cut_in_streak` 42, `candidate_question_unanswered` 51, 59, 61, `duplicate_tool_call` 93, `false_time_up` 93, `move_on_without_hint` 93 (warn), `problem_left_early` 93, `end_announced_without_end` 133 (warn) |
| `rh9_intro_covers_projects.json` | 0 |
| `rh9_unplanned_resume_opener.json` | 0 |
| `rh9_unplanned_topic.json` | 3 fail, 1 note: `same_question_repeated` 11, `promise_unkept` 12 (note), `question_after_close` 26, `question_then_problem` 26 |
| `rh9_wanders_off.json` | 3 fail: `time_spoken` 5, `unrepaired_stumble` 9, `same_question_repeated` 11 |

Changes from the first 2026-12-10 baseline, both from check changes: `same_question_repeated` 127 is gone from the live fixture (it now skips never-played turns, and two of the three asks never played), and `duplicate_tool_call` 14 is gone from `rh9_unplanned_topic` (a `show_problem` that found the problem already up is no duplicate). `test_tracecheck.py::test_the_live_round_03bc5a6f_is_found_check_by_check` still expects `("same_question_repeated", 127)`: that assertion will fail until the test is updated (owner decision; the docs do not change tests).

These are stored records. A code change does not change them; a change to `tracecheck.py` does. A new finding on them after a check change is either a real old defect (note it) or a false positive (fix the check).

**Owner-run** (reads Mongo; the paid ones call OpenRouter):

```bash
# A real session's trace with FINDINGS (reads Mongo, no LLM)
.venv/bin/python -m app.interviewer.trace <session_id>

# The interviewer test suite (last run 2026-12-11: ai-service full suite 3487 passed, 14 skipped; apps/api vitest 1057 passed, tsc clean)
.venv/bin/python -m pytest -q tests/interviewer
# or every ai-service test
pnpm --filter @interviewiq/ai-service test

# Paid: a persona rehearsal, all personas, the measurement batch, the judge
.venv/bin/python scripts/rehearse_flow.py persona scripts/flow_scenarios/personas/hinglish_thinker.json OUT/hinglish
.venv/bin/python scripts/rehearse_flow.py personas scripts/flow_scenarios/personas OUT_DIR
.venv/bin/python scripts/rehearse_flow.py batch scripts/flow_scenarios/personas OUT_DIR --scripted --judge
```

## Fixing a live-round defect

1. Get the evidence: the session id, the owner's description. **Owner-run** if it needs Mongo: `python -m app.interviewer.trace <session_id>`.
2. Read the trace. Check `spoken: false` ("never played") and HEARD lines before you call anything a defect the candidate suffered.
3. For each issue, find the root cause in code: which state allowed it (an order, a gate, the tool menu, a missing rule). Write it down with file and function.
4. Save a sanitized fixture (see [regression-harness.md](regression-harness.md#making-a-fixture-from-a-live-session)) under `tests/interviewer/fixtures/`.
5. Make the trace check find each issue on the fixture: widen an existing check or add one (see "Adding a trace check").
6. Fix the state, not the words: conductor rules, orders, `ToolExecutor.allowed`, `may_leave_problem`. A sentence regex only as a backstop.
7. Add a unit test per fix (fakes in `tests/interviewer/fakes.py`; no network).
8. If the candidate's behaviour was new, add a persona under `scripts/flow_scenarios/personas/` (see "Adding a persona").
9. Run the offline commands. The fixture's findings must stay (they record the bad round); the rehearsals must not gain new findings.
10. Write the incident record ([incidents/](incidents/README.md)), and update [invariants.md](invariants.md) and [footguns.md](footguns.md).

Done means:

- every issue has a root cause, a fix, a check finding on the fixture and a unit test;
- the offline trace runs match the baseline except for intended changes;
- the incident record lists what is still unverified live;
- the owner is told exactly which test suites ran and which did not.

## Adding or changing a tool

1. Add or edit the schema in `tools.py` (`TOOLS`, built with `_tool`). Keep the description short: the model reads it every request.
2. Write the handler `ToolExecutor._<name>`. Return `{"ok": False, "error": "<why, in words the model can act on>"}` on refusal.
3. Decide when it is valid and put that in `ToolExecutor._allowed`. A tool that would be refused must not be on the menu. If you drop a tool from a state, read every order given in that state: a tool an order names must stay on the menu (add the state to `_states()` in `test_pack_lines_tools.py` so `test_every_tool_an_order_tells_the_model_to_call_is_on_the_menu_of_that_state` covers it).
4. Decide whether it is a move (`next_item`, `go_to`, `close_thread` count for one move per turn in `ToolExecutor.execute`) and whether it is refused while the candidate is away (`AWAY_REFUSED`).
5. If the model could write it as text, check `closing.text_tool_call_cue` catches the call shape (`_UNDERSCORE_TOOL` lists underscore names; `_PLAIN_TOOL_CALL` lists plain-word names).
6. If it changes the plan or the screen, make sure the conductor state and the workspace mirror agree after it.
7. Add tests: the handler (ok and refused), the menu in each relevant state, and `ToolExecutor.valid_arguments` for its schema.
8. If misuse is possible in a live round, add a trace check (for example in `duplicate_tool_call`'s `FLOW_TOOLS`).

Done means: the tool is on the menu only when it can succeed; refusals explain themselves; tests cover ok, refused and off-menu; offline traces unchanged.

## Changing a prompt, pack text, fixed line or order text

These are product IP: `prompts.py`, `app/rounds/*.py`, `lines.py`, order texts in `conductor.py` (`BUILD_ON_ORDER`, `PROCESS_ANSWER_ORDER`...).

1. First ask whether code should enforce it instead (see [footguns.md](footguns.md#a-rule-added-only-to-the-prompt)). Prompt text alone does not hold.
2. Keep the change minimal. Mark it DRAFT in your report and quote the old and new text for the owner.
3. For a fixed line pool in `lines.py`: every wording must still pass the talker's rules and the matchers that read a turn (`test_lines.py` has the pool tests).
4. For an order text: the talker must be able to act on it in one turn, and it must not ask for anything a guard blocks (a duration, a number on a clarify turn, a tool that is off the menu). If it names a tool, the order-vs-menu test must cover its state (see "Adding or changing a tool", step 3).
5. Run the offline traces.
6. **Owner-run:** a persona rehearsal that hits the changed text, and the judge, before it goes live. Pool several runs: one batch's judge score is noise (about ±0.5).

Done means: the owner has the exact text diff flagged as DRAFT; no guard blocks the new wording; offline traces unchanged.

## Changing turn-taking, speech-to-text or the voice

1. Read [tuning.md](tuning.md) and the comment block above `ENDPOINTING_MAX_DELAY_S` in `agent.py`.
2. Prefer a setting to a code change. If code: `agent.build_turn_handling`, `agent.interruption_options`, `LiveKitSpeaker`, `worker.build_stt`, `voices.build_tts_for`, `run.InterviewRun._sync_endpointing`.
3. Check the library behaviour in the installed source (livekit-agents version in `requirements.txt`), not from memory. Note the version in your comment.
4. Never make the turn-taking path able to stop a round from starting: `build_turn_handling` must not raise.
5. Add tests in `test_turn_handling.py` / `test_worker.py` / `test_run.py` with fakes.
6. Update `.env.example` and [tuning.md](tuning.md).
7. **Owner-run:** a live round to confirm. Turn-taking cannot be confirmed offline. Ask for the worker log lines that show the mode and waits in effect, and the deployed secrets if it runs on LiveKit Cloud.

Done means: defaults documented; tests with fakes; the owner knows the change is unconfirmed until a live round.

## Changing a model (talker, director, fallback, checks)

1. Settings first: `INTERVIEWER_TALKER_MODEL`, `INTERVIEWER_DIRECTOR_MODEL`, `INTERVIEWER_FALLBACK_MODEL` and their reasoning and temperature settings ([tuning.md](tuning.md)). The graders have their own `EVALUATION_REASONING`: a director change must not move it.
2. Check what the model does with tools and long prompts: does it call optional tools, write tool calls as text, narrate its reasoning? These are the known failure classes.
3. Check every cap, timeout and provider order on its path (`INTERVIEWER_TALKER_TIMEOUT_SECONDS`, `INTERVIEWER_DIRECTOR_TIMEOUT_SECONDS`, `INTERVIEWER_DIRECTOR_TOTAL_BUDGET_SECONDS`, `INTERVIEWER_DIRECTOR_PROVIDER_ORDER`, output caps), and that the new provider's billing errors still read as `LLMBillingError` (`llm.BILLING_STATUSES`, `BILLING_PHRASES`). See [footguns.md](footguns.md#output-caps-from-an-old-provider).
4. **Owner-run:** a persona batch with the judge on the old and the new model, same code, pooled over several runs; compare trace failures, judge scores, first-token latency and cost per turn.
5. Update [tuning.md](tuning.md) and the root `CLAUDE.md` if the owner adopts it.

Done means: the owner has a side-by-side measurement and decides; nothing switches by default without him.

## Adding conductor state

1. Add the attribute in `Conductor.__init__`.
2. Decide whether a restarted run needs it. If yes, add it to `Conductor.checkpoint()` and `Conductor.restore()` (a moment in time as an age: add it to `AGE_FIELDS`), with a default for checkpoints saved before it existed.
3. If no, add it to the commented `EPHEMERAL` set in `test_conductor.py` with the reason. `test_every_conductor_attribute_is_checkpointed_or_listed_as_ephemeral` fails on an attribute that is in neither.
4. Run state outside the conductor (on `InterviewRun`) is saved by `InterviewRun._checkpoint` and restored where the run loads the saved document: add it to both, and to `_record_end` if the evaluation or the trace reads it.

Done means: the field is checkpointed or listed with a reason; a restore test covers it if it is checkpointed.

## Adding a guard predicate or sentence rule

1. Fix the state first (see "Fixing a live-round defect", step 6). A predicate is a backstop.
2. Write the predicate for the shape class, not the words of one trace ([footguns.md](footguns.md#a-guard-regex-written-for-the-words-of-one-trace)).
3. Run it on at least a dozen ordinary sentences of the phases where it applies (mid-problem talk, a hint, a farewell in the questions, talk about code and JSON) and add them as negative tests ([footguns.md](footguns.md#a-guard-written-broadly-drops-ordinary-speech)).
4. Check what is left of a turn when it fires: a turn of bare acknowledgements gets the fill line or the one re-ask (`REASK_ONE_QUESTION`); a turn with nothing gets `SPEAK_AFTER_TOOLS` or the neutral fill. Make sure the fill still fits (a question from the candidate gets the `neutral:question` pool).
5. **Owner-run:** a rehearsal, then read its `blocked` sentences for good speech that was cut.

Done means: positive and negative tests; the turn that remains is still a reply.

## Changing what the director reads

1. Put an input that never changes in a round in `prompts.director_stable_text`; anything that can change goes in the volatile state message (`director_messages`). Never put a volatile field before stable content ([footguns.md](footguns.md#volatile-fields-before-stable-ones)).
2. Keep serialisation deterministic (`_stable_json`); never add a timestamp to the stable message.
3. The transcript stays append-only lines; trim only through `transcript_start`.
4. Candidate text (code, board, comments) goes in windowed (`workspace.window_code`) and stays covered by `DATA_NOT_INSTRUCTIONS`.
5. Update `prompts.director_payload` if a field moves, and the warm-up still sends exactly `director_prefix_messages`.
6. Tests: the prefix tests in `test_prompts.py` (`test_consecutive_director_requests_share_the_system_and_stable_message_and_the_transcript_only_grows_at_its_end`, `test_the_stable_message_is_deterministic_whatever_the_key_order`).
7. **Owner-run:** after a live round, read cached tokens and `provider` in each brief's `usage` (`live_briefs`).

Done means: the stable prefix is byte-identical across requests of a round; the owner knows the cache rate is unmeasured until a live round.

## Adding a trace check

1. Write `def <name>(record) -> list[Finding]` in `tracecheck.py`, with a docstring that says what it finds and cites the incident (`03bc5a6f seq N`).
2. Use `_finding(check, seq, detail, severity)`. Severity: `"fail"` (default) for a defect the candidate experienced; `"warn"` (`WARN`) for a defect that may not have reached them or whose fault is upstream (never played, speech-to-text); `"note"` for a suggestion. Only `fail` makes `trace.py` exit 1.
3. Read spoken turns through `_spoken(record)` or `_each_turn(...)` unless the check is about unplayed turns. Decide and document whether `spoken: false` turns count. If the check counts stored turns of some kind, note it in the docstring: a later change that stops storing them blinds the check ([footguns.md](footguns.md#a-check-that-counts-stored-turns-goes-blind-when-they-stop-being-stored)).
4. Add it to `CHECKS`.
5. If it needs a record field, make sure both record builders carry it: `trace.session_record` (live sessions) and `scripts/rehearse_flow.py` (`ITEM_FIELDS`, `record_of`). A record without the field must switch the check off, never crash it.
6. Tests in `test_tracecheck.py`, using the helpers `record`, `iv`, `cand`, `found`:
   - a positive case (it finds the defect at the right seq);
   - near misses that must stay silent (the reasons the rule allows);
   - on a live fixture: add the expected `(check, seq): severity` to the fixture test;
   - clean records: add the check name to the set in `test_the_new_checks_stay_silent_on_every_good_rehearsal_except_the_defects_known_in_them` if it must stay silent on the `rh9_*` rehearsals.
7. Run the offline traces and update the baseline table above.

Done means: positive, negative and fixture tests; silent on clean rehearsals; the baseline table updated; the check listed in [regression-harness.md](regression-harness.md).

## Adding a persona or rehearsal

1. Copy a spec in `scripts/flow_scenarios/personas/` (fields: `id`, `first_name`, `session`, `shape`, `about`, `behaviour`, `coding`, `max_candidate_turns`, `expect`). Use a made-up first name and a test session.
2. `behaviour` drives a model playing the candidate. Write it as ordered steps that hit the behaviour you want to test.
3. `expect` lists ids from `tracecheck.EXPECTATIONS`. Add a new expectation function there if needed, with a unit test.
4. Add the persona to `test_persona.py` if the listing is tested there (the 2026-12-10 persona is).
5. **Owner-run, paid:** `rehearse_flow.py persona SPEC OUT_PREFIX`, then `rehearse_flow.py check OUT_PREFIX.json`.

Done means: the spec loads offline in tests; its expectations exist; the owner knows the rehearsal itself has not been run.
