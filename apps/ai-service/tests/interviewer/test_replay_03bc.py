"""The 03bc5a6f live round replayed offline: its candidate turns and gaps through the CURRENT conductor, talker and run (helper: replay_03bc.py, which also says
what the replay does not cover). Deterministic, no network, no real sleeping (SimClock). One replay is shared by the tests below."""
import asyncio

import pytest

from app.interviewer.tracecheck import check_record
from tests.interviewer import replay_03bc as R

THINK_FLOOR_S = 540.0          # 60 % of the 900 s timebox of problem 1


@pytest.fixture(scope="module")
def replayed():
    mp = pytest.MonkeyPatch()
    try:
        run, chat, director, printed = asyncio.run(R.replay(mp))
    finally:
        mp.undo()
    return run, chat, director, printed


def _spoken(run):
    return [t for t in run.d.store.turns if t["speaker"] == "interviewer" and t.get("spoken") is not False]


def test_the_tool_call_text_of_seq_38_and_44_is_never_spoken(replayed):
    run, *_ = replayed
    assert not [t["seq"] for t in _spoken(run) if "@@Calling tool" in t["text"] or '"arguments"' in t["text"] or '"name": "reveal"' in t["text"]]
    blocked = [b["rule"] for t in run.d.store.turns for b in t.get("blocked") or []]
    assert "tool_call_text" in blocked                                         # the recorded seq 44 line was dropped by the guard, not spoken


def test_problem_1_is_never_left_or_offered_a_move_before_the_think_floor_and_the_directors_early_move_on_is_dropped(replayed):
    run, chat, *_ = replayed
    core = next(i for i in run.conductor.items if i.item_id == "core-1")
    assert core.started_at is not None
    assert core.ended_at is None or core.ended_at - core.started_at >= THINK_FLOOR_S
    start = core.started_at - R.simulate.SimClock.START
    offered_inside = [t for t, names in chat.stamps if start + 1 < t < start + THINK_FLOOR_S and ({"next_item", "go_to"} & set(names))]
    assert offered_inside == []                                                # no move on the menu while the floor has not passed (it comes back after)
    moves = [t for t in run.d.store.turns if t["speaker"] == "interviewer" and any(c["name"] == "next_item" and (c.get("result") or {}).get("ok") for c in t.get("tool_calls") or []) and t["item_id"] == "core-1"]
    assert moves == []
    dropped = [d for b in run.d.store.briefs for d in (b.get("outcome") or {}).get("dropped", [])]
    assert "plan_change:move_on" in dropped                                    # the fake director asked for it from the first brief on problem 1: every one was refused


def test_an_ending_line_without_an_end_order_is_not_spoken_and_the_real_ending_is(replayed):
    run, *_ = replayed
    said_end = [t for t in _spoken(run) if "end the interview here" in t["text"]]
    assert len(said_end) == 1 and any(o["kind"] == "end" for o in said_end[0]["orders"]) and said_end[0]["seq"] == max(t["seq"] for t in _spoken(run))
    assert any(b["rule"] == "ending_unordered" for t in run.d.store.turns for b in t.get("blocked") or [])      # the recorded seq 133 sentence, held back earlier


def test_a_question_about_how_the_interview_ends_gets_an_answer_question_order(replayed):
    run, *_ = replayed
    turns = run.d.store.turns
    asks = [n for n, t in enumerate(turns) if t["speaker"] == "candidate" and "interview end" in t["text"]]
    assert asks
    for n in asks:
        reply = next(t for t in turns[n + 1:] if t["speaker"] == "interviewer")
        assert any(o["kind"] == "answer_question" for o in reply["orders"]), (turns[n]["seq"], reply["seq"])


def test_the_replayed_record_has_no_finding_from_the_checks_the_round_2_fixes_target(replayed):
    run, *_ = replayed
    targeted = {"tool_call_spoken", "narration_spoken", "internal_id_spoken", "duplicate_tool_call", "problem_left_early", "move_on_without_hint", "false_time_up",
                "end_announced_without_end", "candidate_question_unanswered", "time_spoken", "cut_in_streak", "third_reask", "checkin_before_problem_line", "same_question_repeated"}
    found = [(f["check"], f["seq"]) for f in check_record(R.run_record(run)) if f["check"] in targeted]
    assert found == []


def test_the_third_ask_of_what_does_one_call_return_is_held_by_the_guard_and_the_turn_builds_on_what_they_said(replayed):
    run, *_ = replayed
    held = [t for t in run.d.store.turns if any(b["rule"] == "question_loop" and "call" in (b.get("sentence") or "") for b in t.get("blocked") or [])]
    assert held and any(o["kind"] == "drop_question" for o in held[0]["orders"])
