"""The fallback playbook rules are written in the manner of the slot's round: a pack's own line wherever the generic one would break
that pack's rules (audit 2026-12, section 4)."""
import re

import pytest

from app.blueprint import stages as ST
from app.blueprint.models import PlaybookOut
from app.blueprint.vocabulary import (ACTIONS, DEFAULT_BRANCHES, PACK_DEFAULT_BRANCHES, PINNED_ACTIONS, default_branch,
                                      required_conditions)
from app.rounds.compose import PACKS, pack_for

ROUND_TYPES = ("dsa", "online-assessment", "system-design", "lld", "behavioural", "hiring-manager")

# Words no interviewer of these rounds may open a reaction with: praise or a verdict (behavioural: "praise nothing"; design and
# hiring manager: "no verdicts"), and a time line the base forbids unless five minutes or fewer are left.
PRAISE = re.compile(r"\b(great|good|nice|interesting|excellent|perfect|well done|that works)\b", re.I)
TIME = re.compile(r"out of time|short of time|\bminutes?\b", re.I)


@pytest.mark.parametrize("round_type", ROUND_TYPES)
def test_every_default_line_keeps_its_packs_rules(round_type):
    banned = [re.compile(p, re.I) for p in pack_for(round_type).banned_spoken]
    for condition in required_conditions(round_type):
        action, say, _notes = default_branch(condition, round_type)
        assert action in ACTIONS and len(say) >= 3
        assert not TIME.search(say), (round_type, condition, say)
        assert not any(b.search(say) for b in banned), (round_type, condition, say)
        if round_type != "dsa":
            assert not PRAISE.search(say), (round_type, condition, say)


def test_the_behavioural_defaults_neither_praise_nor_offer_a_hint_and_serve_the_hiring_manager_and_culture_slots():
    for round_type in ("behavioural", "hiring-manager"):
        assert default_branch("strong_story", round_type) == ("ask_follow_up", "Okay. What would you do differently next time?", "")
        assert "hint" not in default_branch("asks_for_answer", round_type)[1].lower()
        assert default_branch("over_time", round_type)[1] == "Okay. Let's leave that one there."
    # a condition the pack does not list keeps the generic rule
    assert default_branch("only_we", "behavioural") == DEFAULT_BRANCHES["only_we"]
    assert default_branch("stuck", "dsa") == DEFAULT_BRANCHES["stuck"] and default_branch("stuck") == DEFAULT_BRANCHES["stuck"]
    assert default_branch("stuck", "no-such-round") == DEFAULT_BRANCHES["stuck"]


def test_an_assessment_default_gives_no_hint_and_asks_nothing_about_the_solution():
    assert default_branch("asks_hint", "online-assessment")[0] == "decline_politely"
    assert default_branch("stuck", "online-assessment")[0] != "give_hint"
    for condition in ("wrong_approach", "partially_correct", "correct_suboptimal", "correct_optimal", "bug_in_code"):
        assert "?" not in default_branch(condition, "online-assessment")[1]
    # the DSA round keeps the generic rules: the assessment's are keyed by its exact round type, not its family
    assert default_branch("asks_hint", "dsa") == DEFAULT_BRANCHES["asks_hint"]


def test_a_pinned_action_stays_pinned_in_every_pack():
    for rules in PACK_DEFAULT_BRANCHES.values():
        for condition, (action, _say, _notes) in rules.items():
            if condition in PINNED_ACTIONS:
                assert action == PINNED_ACTIONS[condition]
    assert set(PACK_DEFAULT_BRANCHES) <= set(PACKS)
    for round_type in ROUND_TYPES:
        for condition, want in PINNED_ACTIONS.items():
            assert default_branch(condition, round_type)[0] == want


def test_the_generic_time_line_no_longer_says_the_round_is_nearly_out_of_time():
    assert "nearly out of time" not in DEFAULT_BRANCHES["over_time"][1]


def _playbook(branches):
    return PlaybookOut.model_validate({
        "ask": {"opening": "Tell me about a time you disagreed with a teammate.", "clarifications": []},
        "hint_ladder": [{"step": n, "hint": f"narrowing step {n} of the ladder"} for n in (1, 2, 3)],
        "branches": branches, "probes": ["What did you do?"], "follow_ups": ["What changed?"],
        "expectations": {"must_show": ["a specific situation"], "strong_signals": [], "weak_signals": []},
        "evaluation_signals": [{"signal": "ownership", "observe": "Says what they did themselves."}]})


def test_backfill_pin_and_scrub_use_the_slots_round():
    out = _playbook([{"condition": "vague_answer", "action": "probe_deeper", "say": "Can you give me one specific example?"},
                     {"condition": "asks_for_answer", "action": "give_hint", "say": "Here is what a strong answer has."},
                     {"condition": "nervous", "action": "encourage", "say": "You mentioned X earlier, take that."}])
    filled = ST.backfill_branches(out, ["vague_answer", "strong_story", "over_time"], "behavioural")
    by = {b.condition: b for b in filled.branches}
    assert by["strong_story"].say == "Okay. What would you do differently next time?" and by["strong_story"].notes.startswith("default rule")
    assert by["over_time"].say == "Okay. Let's leave that one there."
    pinned, changed = ST.pin_actions(ST.scrub_placeholders(filled, "behavioural"), "behavioural")
    by = {b.condition: b for b in pinned.branches}
    assert changed == ["asks_for_answer"] and by["asks_for_answer"].action == "decline_politely" and "hint" not in by["asks_for_answer"].say.lower()
    assert by["nervous"].say == "Even a small example works."
    # with no round given the generic rules still apply (older callers)
    assert {b.condition: b for b in ST.backfill_branches(out, ["strong_story"]).branches}["strong_story"].say == DEFAULT_BRANCHES["strong_story"][1]


# ---------------------------------------------------------------- unknown round types (audit section 4, item 6)

def test_an_unknown_round_type_falls_back_to_dsa_and_says_so_once(caplog):
    import logging

    from app.blueprint import vocabulary as V
    V._WARNED_UNKNOWN.discard("take-home")
    with caplog.at_level(logging.WARNING, logger="app.blueprint.vocabulary"):
        assert V.family("take-home") == "dsa" and pack_for("take-home").pack_id == "dsa"
        assert V.family("take-home") == "dsa"
    warned = [r for r in caplog.records if "take-home" in r.getMessage()]
    assert len(warned) == 1 and "unknown round type" in warned[0].getMessage()


def test_a_known_round_type_or_older_name_is_never_logged_as_unknown(caplog):
    import logging

    from app.blueprint import vocabulary as V
    with caplog.at_level(logging.WARNING, logger="app.blueprint.vocabulary"):
        for round_type in ROUND_TYPES:
            assert V.canonical_round_type(round_type) == round_type and pack_for(round_type).pack_id == round_type
        assert pack_for("oa").pack_id == "online-assessment" and pack_for("hld").pack_id == "system-design"
        assert pack_for("object-design").pack_id == "lld" and pack_for("behavioral").pack_id == "behavioural"
        assert pack_for("hr").pack_id == "hiring-manager" and pack_for("project").pack_id == "hiring-manager"
        assert V.family("coding") == "dsa" and V.family("machine-coding") == "lld" and V.family("System_Design") == "system-design"
    assert not caplog.records
    assert set(V.ROUND_TYPE_ALIASES.values()) <= set(V.FAMILY_OF_ROUND)
