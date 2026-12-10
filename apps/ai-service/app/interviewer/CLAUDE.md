# Live interviewer: rules for agents working here

The live voice interviewer (Module 03). `InterviewRun` (`run.py`) wires the conductor (rules in plain code, no LLM), the talker (a streamed model turn with tools), the director (a background model that writes briefs), the workspace and the Mongo store. The worker (`worker.py`, `agent.py`) is the thin LiveKit adapter. Full docs: [docs/interviewer/](../../docs/interviewer/README.md).

## Non-negotiable rules

Each rule has its why, its code and its guard in [invariants.md](../../docs/interviewer/invariants.md).

1. Only speech reaches the voice: no tool-call text, ids, internal words, reasoning or durations (`TalkerTurn._screen`, `guard.LeakGuard`).
2. The round is said to end only on an end order or in its closing (`ToolExecutor.end_allowed`, rule `ending_unordered`). Endings are said in fixed words.
3. Conduct ends a round only through the conduct ledger (`Conductor.on_conduct`), never through the talker's own words.
4. The model is offered only the tools valid now (`ToolExecutor.allowed`), and makes one move per turn (`ToolExecutor.execute`). Every tool an order names is on that state's menu (`test_pack_lines_tools.py`).
5. One think floor for every way off a problem (`Conductor.may_leave_problem`, `think_floor_s`). Only a give-up, time-up, pending wrap-up or a "strong" director signal frees a problem earlier.
6. A struggle move-on needs a hint offered first while a ladder step remains (`Conductor._apply_change`); the conductor offers it itself (`Conductor.maybe_offer_hint`). A move-on order carries its true reason (`Conductor.move_on_order`).
7. No third ask of one thing: asks count per goal on a problem (new evidence resets them), and the second repeat orders `BUILD_ON_ORDER`, `WAIT_ORDER` or a hint offer (`Conductor.repeat_limit`, `_count_ask`).
8. Every candidate question is answered or stays owed (`Conductor.candidate_question`, `ANSWER_ORDERS`, order `answer_question`).
9. The outline names only parts the plan still has (`closing.promised_parts`, `ToolExecutor.remaining_parts`).
10. The problem line is said once, and no check-in or nudge comes before it (`Conductor.add_problem_line`, `Conductor.line_hold`).
11. Problem-change, second-problem and refusal limits live in code (`Conductor.allowed_change_actions`, `CHANGE_CAP`, `REFUSAL_CEILING`, `will_skip_next_problem`). The model only picks inside them.
12. The store holds no scores. Times are stored in seconds (`run.epoch_seconds`).
13. Every fault ends the round as `technical` and the end is always recorded: session `error`/`close`, dead speech-to-text, a billing refusal (`LLMBillingError`: no retry, no failover, one fixed line). One back-off owner per failure (`Director._failed`; `SMALL_CHECK_FAILURES` for the small checks).
14. A late director brief applies nothing (`InterviewRun._on_brief`). The director's request keeps a stable prefix: stable content first, volatile last (`prompts.director_messages`).
15. Every `Conductor` attribute is checkpointed or listed in the `EPHEMERAL` set of `test_conductor.py`. Candidate code reaches models windowed and as data (`workspace.window_code`, `DATA_NOT_INSTRUCTIONS`).

## Mandatory workflow for any change

1. Read [architecture.md](../../docs/interviewer/architecture.md), [invariants.md](../../docs/interviewer/invariants.md) and [footguns.md](../../docs/interviewer/footguns.md).
2. Reproduce from evidence: a saved trace (`python -m app.interviewer.trace <session>`) or a fixture (`--file`). Read the FINDINGS. Check `spoken: false` turns: the candidate never heard them.
3. Fix it in conductor or tool state (what is allowed now), not with a new regex for the words of one trace. A regex is a backstop only.
4. Add or widen a trace check in `tracecheck.py` and a unit test. A live defect also becomes a fixture finding.
5. Run the offline trace check on every fixture (commands in [change-checklist.md](../../docs/interviewer/change-checklist.md)).
6. Update the docs: invariants, footguns, the incident log under [incidents/](../../docs/interviewer/incidents/README.md), and `README.md` here.
7. Tell the owner plainly that no test suite was run, unless he asked for it. Do not run test bodies by hand as a "quick check".

## Still unverified (2026-12-10 and 2026-12-11 work)

Tests were run 2026-12-11 after a third round of fixes: ai-service full suite `3487 passed, 14 skipped`; `apps/api` vitest `1057 passed`, tsc clean. A live round is still needed for the live-only items; live confirmation, DRAFT wording review and the owner's `interviewer-dev` env change are pending. The one list: [audits/2026-12-10-audit.md](../../docs/interviewer/audits/2026-12-10-audit.md#still-open).

## Owner preferences that apply here

- No auto-commit. Leave work in the working tree; the owner commits.
- Run pytest, tsc or eslint only when the owner asks. "It compiles" is not "it works": say what was not run.
- No paid LLM calls without asking: no rehearsal, persona, judge or simulate run, no worker start, no real session.
- Never edit `apps/ai-service` `.py` files while prep runs are in flight (`uvicorn --reload` restarts the service and cuts them).
- Prompt text (`prompts.py`), pack text (`app/rounds/`), fixed lines (`lines.py`, and the fixed lines in `run.py` and `talker.py`) and order texts in `conductor.py` are product IP. Draft, keep it minimal, and list every change for owner review.
- Write "resume" (plain, no accents) in anything a candidate sees.
- Another agent may edit this repo at the same time. Check file mtimes before editing; never revert changes you did not make.

## Docs

- [Index and "which doc do I need"](../../docs/interviewer/README.md)
- [Architecture](../../docs/interviewer/architecture.md)
- [Invariants](../../docs/interviewer/invariants.md)
- [Footguns](../../docs/interviewer/footguns.md)
- [Change checklists](../../docs/interviewer/change-checklist.md)
- [Regression harness](../../docs/interviewer/regression-harness.md)
- [Tuning (settings)](../../docs/interviewer/tuning.md)
- [Incidents](../../docs/interviewer/incidents/README.md)
- [Audits](../../docs/interviewer/audits/2026-12-10-audit.md)
