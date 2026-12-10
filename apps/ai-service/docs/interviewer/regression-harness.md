# Regression harness

What exists to catch a regression in the live interviewer, and the policy for using it. Paths are under `apps/ai-service/`.

## Policy

Every live defect becomes, before the fix is called done:

1. a finding on a saved fixture (`tests/interviewer/fixtures/`), so the bad round stays reproducible offline;
2. a trace check in `app/interviewer/tracecheck.py` that finds it, with positive and negative unit tests;
3. a unit test of the fix itself;
4. a row in [invariants.md](invariants.md) when it is a rule, and an incident record in [incidents/](incidents/README.md).

A fix without a check will regress silently: nobody re-reads transcripts.

## The pieces

| Piece | Where | Cost | What it does |
| --- | --- | --- | --- |
| Trace checks | `app/interviewer/tracecheck.py` (`CHECKS`, `check_record`) | free | Pure functions over a run record. Each returns findings `{check, seq, detail, severity}`. |
| Persona expectations | `tracecheck.EXPECTATIONS`, `check_expectations` | free | Pass/fail checks a persona spec asks for (`expect`). |
| Trace CLI | `app/interviewer/trace.py` | free with `--file`; reads Mongo with a session id | Prints the round (every turn, orders, guard blocks, tool calls, timings, briefs) and a FINDINGS section. Exit 1 on any `fail`; exit 2 on a file that is not JSON or not a run record (no `turns` list). |
| Fixtures | `tests/interviewer/fixtures/live_03bc5a6f.json`, `fixtures/rehearsals/rh9_*.json` | free | Saved records the tests and the CLI read. |
| Unit tests | `tests/interviewer/` | free (owner runs them) | Fakes for the chat, speaker and workspace (`fakes.py`). No network. |
| Offline replay | `tests/interviewer/replay_03bc.py`, `tests/interviewer/test_replay_03bc.py` | free (owner runs them) | The 03bc5a6f candidate's turns and gaps through the current conductor, talker and run, with a scripted model and director (below). |
| Order-vs-menu test | `test_pack_lines_tools.py::test_every_tool_an_order_tells_the_model_to_call_is_on_the_menu_of_that_state` | free (owner runs it) | Builds each conductor state an order is given in and checks every tool the order text names is on `ToolExecutor.allowed`'s menu there. |
| Text simulator | `app/interviewer/simulate.py` | **paid** (OpenRouter) | Runs the same `InterviewRun` on a stored blueprint with a script or the keyboard. Reads Mongo. |
| Rehearsals | `scripts/rehearse_flow.py` | `check` and `compare` and `variety` are free; `run`, `persona`, `personas`, `batch`, `judge` are **paid** | Scripted and model-played candidates, the judge, and the checks over records. |
| Personas | `scripts/flow_scenarios/personas/*.json` | paid to run | Candidate behaviours, each with its `expect` list. `hinglish_thinker.json` is the 03bc5a6f candidate's behaviour. |

## Trace CLI

```bash
cd apps/ai-service
.venv/bin/python -m app.interviewer.trace --file RECORD.json                 # the round, then FINDINGS
.venv/bin/python -m app.interviewer.trace --file RECORD.json --findings-only  # FINDINGS only
.venv/bin/python -m app.interviewer.trace <session_id>                       # a live session (reads Mongo; owner-run)
```

A live session is wrapped by `trace.session_record`: its turns and briefs, and from the run's last checkpoint the items (with clock, hint step, `ended_by`), flow log, signals, gave-up items, extensions, plan changes and promises. The blueprint's arc is not in the run document, so `outline_not_in_plan` runs on the items alone for a live session. `scripts/rehearse_flow.py check --session ID` uses the same wrapper.

Severity: `fail` is a defect the candidate experienced; `warn` is one that may not have reached them, or whose fault is upstream; `note` is a suggestion. Only `fail` sets exit 1. (`rehearse_flow.py check` counts the same way.)

## The checks

"Fails when" is a short form of each function's docstring; read the docstring before relying on a check. Severity is `fail` unless the row says otherwise.

| Check | Fails when | Severity |
| --- | --- | --- |
| `silent_reply` | An interviewer turn with no words right after the candidate said something that wanted an answer. | fail |
| `narration` | The interviewer narrates the conversation or its decisions. | fail |
| `internal_id` | An internal id (item, slot) is spoken. | fail |
| `tool_call_spoken` | A tool call or tool result is spoken as text (`closing.leaks_tool_call` plus `TOOL_TEXT_BACKSTOP`). | fail |
| `format_confirmation` | "Does that format sound okay?" asked other than once, inside the outline turn. | fail |
| `third_reask` | The conductor's own re-ask rule counts a third re-ask on one part. Skips cut-off, failed and never-played turns. | fail |
| `problem_without_candidate` | A problem ended with the candidate never having spoken on it. | fail |
| `outline_twice` | The round explained again, unasked. | fail |
| `intro_after_done` | The introduction asked for again after the plan moved on. | fail |
| `double_goodbye` | A second goodbye (never-played turns skipped). | fail |
| `double_ack` | A turn acknowledges twice or says one sentence again. | fail |
| `code_claim` | A claim about code before any code was typed (persona records). | fail |
| `planned_later` | "I planned to ask that later" excuses. | fail |
| `unrepaired_stumble` | A stumble the repair should have fixed reached the voice. | fail |
| `false_continuity` | Links to a topic as if under discussion when it was not. | fail |
| `promise_unkept` | A promise to come back seems kept nowhere. | note |
| `screen_claim_unshown` | Says the problem is on screen before any `show_problem` succeeded. | fail |
| `question_then_problem` | Asks something and puts the problem up in one turn. | fail |
| `filler_after_start` | The neutral fallback line right after "I'll start coding". | fail |
| `verdict_streak` | Three turns in a row open with a verdict. | note |
| `left_problem_in_words` | Says the coding is done while the plan stays on the problem. | fail |
| `non_english` | A sentence in a non-Latin script. | fail |
| `reasoning_aloud` | The model's private reasoning spoken. | fail |
| `screen_failed` | Claims the screen failed while the problem was on it. | fail |
| `new_topic_while_coding` | Opens another topic as the candidate starts to code. | fail |
| `second_transition` | Two moves on in one turn. | fail |
| `question_after_close` | A coding question in the turn that closes the coding. | fail |
| `after_problem_line` | Words after the run's problem line in the same turn. | fail |
| `problem_line_twice` | One problem's put-up line in two turns. | fail |
| `time_spoken` | A length of time said aloud. | fail |
| `round_words` | A word the round's pack forbids. | fail |
| `requirement_invented` | A requirement the problem text does not state (needs the blueprint). | fail |
| `hint_from_other_problem` | A hint from a problem not yet shown. | fail |
| `highlight_ignored` | A question about highlighted text answered with no word of it. | fail |
| `board_unreadable` | Calls typed board text unreadable. | fail |
| `conduct_warn_then_end` | A conduct warning and an ending on one remark. | fail |
| `limits_after_reveal` | A number spoken after the constraints were revealed. | fail |
| `question_pileup` | Three questioning turns in a row with no candidate turn. | fail |
| `reply_restated` | A turn starts with the whole previous turn. | fail |
| `ack_after_question` | A bare "Okay." after the turn's question. | fail |
| `changes_over_cap` | More problem changes than `CHANGE_CAP`. | fail |
| `change_without_refusal` | The first change given with no refusal before it. | fail |
| `change_flow_valid` | Any hard limit of the change flow broken. | fail |
| `repeated_refusal` | A refusal repeats a point an earlier one made. | fail |
| `warning_glued` | A warning said together with anything else. | fail |
| `move_announced_not_made` | Says the interview is moving and the plan did not move. | fail |
| `ended_on_question` | The round ended right after a question to the candidate. | fail |
| `outline_unkept` | A promised area never asked about or dropped with notice. | fail |
| `outline_mismatch` | The spoken outline disagrees with the promises. | fail |
| `repeated_opener` | A turn opens with the same words as the one before, or a third time in five turns. | fail |
| `problem_left_early` | A problem left before its think floor with no give-up, swap, time-up, wrap-up or `strong` signal. | fail |
| `move_on_without_hint` | A problem left as a struggle with no hint given. | warn |
| `false_time_up` | Says a problem's time is up when it was not. | fail |
| `end_announced_without_end` | Announces the end with no end order while the round goes on. | warn if never played, fail if played |
| `same_question_repeated` | The same question three times on one part, by shared content words too. Skips never-played turns (since round 2 of 2026-12-10; it used to count them). | fail |
| `candidate_question_unanswered` | A direct question to the interviewer not answered within 2 interviewer turns. An answer through an order (`answer_question`, `reveal_request`, `hint_request`...), the change flow or a section or reveal that worked counts (`_answer_route`); a reveal never answers a process question. | fail |
| `cut_in_streak` | More than 4 interviewer replies cut off before a word. Reads the run's `cut_ins` entries and the old form (an empty interrupted turn) for earlier records. | fail |
| `outline_not_in_plan` | The outline names a part the plan has none for. | fail |
| `checkin_before_problem_line` | A check-in on a problem before its problem line. | fail |
| `duplicate_tool_call` | A move repeated in one turn (same arguments, refused or `already`), or another flow tool doing its work twice. A second `show_problem` that found the problem already up is no finding. | fail |
| `director_overrun` | More than 8 briefs in any 60 s, or a brief slower than 20 000 ms (one finding each). | warn |
| `candidate_text_placeholder` | A candidate turn stored as `ignored`, `null` or similar (speech-to-text output for a noise). | warn |

## Fixtures

| Fixture | What it is | Expected |
| --- | --- | --- |
| `fixtures/live_03bc5a6f.json` | The 2026-12-10 live round, sanitized. | The 03bc5a6f findings (see `test_tracecheck.py::test_the_live_round_03bc5a6f_is_found_check_by_check`); exit 1. The test asserts that `same_question_repeated` does not fire at seq 127: seqs 115, 119 and 125 (the same ask) were never played, so the candidate heard it once. |
| `fixtures/rehearsals/rh9_*.json` | Four scripted rehearsal records. | The new 2026-12-10 checks stay silent (`test_the_new_checks_stay_silent_on_every_good_rehearsal_except_the_defects_known_in_them`). Older known findings: see the baseline in [change-checklist.md](change-checklist.md#commands). |
| `fixtures/dsa_orders.json`, `fixtures/interviewer_lines.jsonl` | Snapshot data for order and line tests. | Read by their own tests. |

### Making a fixture from a live session

The record shape is what `trace.session_record` returns (plus `arc` from the blueprint if you have it). The 03bc5a6f fixture has: `session_id`, `candidate_id`, `shape_id`, `round_minutes`, `end_reason`, `arc`, `probes`, `promises`, `signals`, `gave_up_items`, `extensions`, `plan_changes`, `flow_log`, `items`, `turns`, `briefs`, `provenance`.

1. **Owner-run** (reads Mongo): load it with `trace.load_session_record(session_id)`, or export `live_runs`, `live_turns`, `live_briefs` for the session.
2. Strip and replace:
   - session and candidate ids: replace with fixed fake UUIDs;
   - the candidate's name, the interviewer persona's name, and resume details (project names, employers, colleges) in every text: interviewer turns, candidate turns, briefs, orders, `blocked` sentences;
   - emails, phone numbers, URLs, account handles;
   - model usage, provider, cost and `conduct_check` / `change_decision` internals unless a check needs them.
3. Keep what the checks read: per turn `seq`, `speaker`, `text`, `item_id`, `at`, `orders`, `tool_calls` (with `result`), `blocked`, `repaired`, `fixed`, `interrupted`, `spoken`, `heard`, `cut_off`, `addressed`, timing fields; per item the clock fields, `hint_step`, `turns`, `coded`, `status`, `ended_by`; per brief `at`, `latency_ms`, `triggers`, `brief`, `outcome`.
4. Add `provenance`: where it came from, the date, and what was replaced.
5. Run `trace --file` on it and check the findings are the incident's, at the same seq numbers as the raw trace.
6. Add the fixture test (expected `(check, seq): severity`) to `test_tracecheck.py`.

## Offline replay of 03bc5a6f

`tests/interviewer/replay_03bc.py` replays the fixture's candidate side through the current code with `simulate` and a `SimClock`: each candidate line at its recorded gap, a fake talker chat that answers the candidate's latest words with the sentences and tool calls the live model gave to the same words (`<silent>` for words it never heard), and a fake director that briefs `struggling` with a `move_on` on problem 1 every time it is asked. No network, no real sleeping. `test_replay_03bc.py` asserts on the result: no tool-call text spoken, problem 1 not left before its floor, no unordered ending, an `answer_question` order for the process question, and no finding from the checks the round-2 and round-3 fixes target (`same_question_repeated` included, since 2026-12-11); the third ask of "what does one call return" is held by the `question_loop` guard and the turn builds on what they said.

What it does not cover: a stand-in two-problem DSA blueprint (`fixtures.blueprint`, 30 minutes), not the real one; no audio, endpointing, cut-ins or loudness; no typed code or pointer activity; and a scripted model, so the live model's later turns diverge once the new code behaves differently. The scripted model still repeats because the old one did: the repeat is held by the conductor's per-problem record (`Conductor.ask_record`, `held_ask`) and the talker's `question_loop` rule, not avoided by the model. The fake talker calls only tools on the menu it is offered: a recorded call the menu no longer offers is not made (see [footguns.md](footguns.md#a-fake-model-that-calls-tools-off-the-menu)).

## Personas and rehearsals

`scripts/rehearse_flow.py` (its module docstring has every command). Free: `check RECORD.json...` (and `--session`, which reads Mongo), `compare`, `variety`. Paid: `run`, `persona`, `personas`, `batch`, `judge`. `app/interviewer/simulate.py` is paid too.

The persona specs in `scripts/flow_scenarios/personas/`: `bad_connection`, `behavioural_round`, `drifter`, `highlighter`, `hinglish_thinker`, `jumps_ahead`, `pushy_candidate`, `quiet_thinker`, `strong_fresher`, `struggler_gives_up`, `unplanned_story`. Each spec names a stored session whose blueprint it runs on.

Judge scores are noisy (about ±0.5 per batch): pool several runs before comparing. Every guard batch has produced false drops before: after adding a guard, read the `blocked` sentences of a rehearsal for good speech that was cut.
