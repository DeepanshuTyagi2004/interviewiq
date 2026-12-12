"""Fixed vocabularies the blueprint is written in (spec §8.1, §8.2).

The live interviewer classifies each moment into one of these conditions and follows the slot's rule
for it; a closed vocabulary keeps playbooks checkable (every slot must cover every condition of its
family) and the interview traceable for scoring.
"""
from __future__ import annotations

import logging
from typing import Literal

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------- round families

FAMILY_OF_ROUND = {
    "dsa": "dsa",
    "online-assessment": "dsa",
    "system-design": "system-design",
    "lld": "lld",
    "behavioural": "behavioural",
    "hiring-manager": "behavioural",
}

# Names a round has gone by outside the six round types: the web's first practice presets (`apps/web/features/loops/presets.ts`, whose
# ids were once stored as the type) and older spellings. Each is mapped on purpose to the round type that runs it; a name that is
# neither a round type nor listed here is unknown.
ROUND_TYPE_ALIASES = {
    # the web's first practice presets, by id, with the round type each preset declares
    "coding": "dsa", "sql-data": "dsa",
    "architecture": "system-design", "frontend": "system-design", "backend-api": "system-design", "ml-ai": "system-design",
    "devops": "system-design",
    "object-design": "lld", "browser": "lld", "debugging": "lld", "machine-coding": "lld",
    "project": "hiring-manager", "leadership": "hiring-manager",
    # older spellings
    "oa": "online-assessment", "online_assessment": "online-assessment",
    "system_design": "system-design", "hld": "system-design",
    "low-level-design": "lld", "low_level_design": "lld", "machine_coding": "lld",
    "behavioral": "behavioural", "hiring_manager": "hiring-manager", "hr": "hiring-manager",
}

# What an unknown round is run as. It is a fallback, never a silent one: `family` logs every unknown name once.
UNKNOWN_ROUND_FAMILY = "dsa"
_WARNED_UNKNOWN: set[str] = set()


def canonical_round_type(round_type: str | None) -> str | None:
    """The round type a name stands for: itself when it is one of the six, its mapped type when it is a known older name, else None."""
    name = (round_type or "").strip().lower()
    if name in FAMILY_OF_ROUND:
        return name
    return ROUND_TYPE_ALIASES.get(name)


def family(round_type: str | None) -> str:
    """The family a round runs as. A known older name runs as its mapped round type; an unknown name falls back to the DSA family, and
    that is logged (once per name) so it is never silent."""
    known = canonical_round_type(round_type)
    if known is not None:
        return FAMILY_OF_ROUND[known]
    name = str(round_type or "")
    if name not in _WARNED_UNKNOWN:
        _WARNED_UNKNOWN.add(name)
        logger.warning("[rounds] unknown round type %r: running it as the %s family (add it to ROUND_TYPE_ALIASES to map it on purpose)",
                       name, UNKNOWN_ROUND_FAMILY)
    return UNKNOWN_ROUND_FAMILY


# ---------------------------------------------------------------- conditions

COMMON_CONDITIONS = ("stuck", "long_silence", "asks_clarification", "asks_hint", "asks_for_answer",
                     "off_topic", "seen_before", "over_time", "nervous")

FAMILY_CONDITIONS = {
    "dsa": ("wrong_approach", "partially_correct", "correct_suboptimal", "correct_optimal", "bug_in_code"),
    "lld": ("wrong_approach", "partially_correct", "correct_suboptimal", "correct_optimal", "bug_in_code"),
    "system-design": ("skips_requirements", "shallow_design", "ignores_scale", "strong_design"),
    "behavioural": ("vague_answer", "no_result", "only_we", "inconsistent", "strong_story"),
}

ALL_CONDITIONS = tuple(dict.fromkeys(COMMON_CONDITIONS + tuple(c for cs in FAMILY_CONDITIONS.values() for c in cs)))

# What each condition means. The playbook writer sees these (bare names were misread: "seen_before"
# came back as "I've seen this before" or "the candidate repeated a story"). PRODUCT IP draft.
CONDITION_MEANINGS: dict[str, str] = {
    "stuck": "the candidate can't see how to start or how to continue",
    "long_silence": "the candidate has said nothing for a while",
    "asks_clarification": "the candidate asks about requirements, inputs, constraints or scope",
    "asks_hint": "the candidate asks for a hint",
    "asks_for_answer": "the candidate asks to be told the answer or the solution",
    "off_topic": "the candidate talks about something unrelated to this question",
    "seen_before": "the candidate says they already know this exact question (solved it before, or already answered it "
                   "earlier in this interview); move to a different question",
    "over_time": "this question's time is up",
    "nervous": "the candidate sounds anxious, apologises a lot or freezes",
    "wrong_approach": "the candidate commits to an approach that can't work",
    "partially_correct": "the approach works but misses cases or requirements",
    "correct_suboptimal": "a correct solution that is slower or heavier than needed",
    "correct_optimal": "a correct, optimal solution",
    "bug_in_code": "the code has a bug",
    "skips_requirements": "the candidate starts designing before agreeing requirements and scale",
    "shallow_design": "boxes and arrows with no depth on any component",
    "ignores_scale": "the design ignores the stated load, data size or growth",
    "strong_design": "a sound design that covers the requirements",
    "vague_answer": "the story stays general, with no specific situation",
    "no_result": "the story has no outcome",
    "only_we": "the candidate only says 'we' and never what they did themselves",
    "inconsistent": "details contradict what the candidate said earlier",
    "strong_story": "a specific story with the candidate's own actions and a result",
}

# Conditions whose action is fixed by policy. A playbook branch with another action is replaced by the
# default rule below, so the live interviewer always reacts the same way to these moments.
PINNED_ACTIONS: dict[str, str] = {
    "seen_before": "switch_to_reserve",
    "asks_for_answer": "decline_politely",
    "off_topic": "redirect",
    "over_time": "wrap_up_slot",
}


# Slots holding a technical round's behavioural part ("Coding + Leadership Principles") carry this prefix.
CULTURE_PREFIX = "culture-"


def is_culture_slot(slot_id: str) -> bool:
    return slot_id.startswith(CULTURE_PREFIX)


def slot_round_type(round_type: str, slot_id: str) -> str:
    """The round type a slot is run as: behavioural for a technical round's behavioural part."""
    return "behavioural" if is_culture_slot(slot_id) else round_type


def required_conditions(round_type: str) -> tuple[str, ...]:
    """Every condition a slot of this round must have a rule for."""
    return COMMON_CONDITIONS + FAMILY_CONDITIONS[family(round_type)]


# ---------------------------------------------------------------- actions

ACTIONS = ("give_hint", "clarify", "probe_deeper", "ask_follow_up", "reframe", "redirect", "encourage",
           "acknowledge_move_on", "ask_complexity", "ask_dry_run", "switch_to_reserve", "decline_politely",
           "wrap_up_slot")

Action = Literal["give_hint", "clarify", "probe_deeper", "ask_follow_up", "reframe", "redirect", "encourage",
                 "acknowledge_move_on", "ask_complexity", "ask_dry_run", "switch_to_reserve", "decline_politely",
                 "wrap_up_slot"]

# ---------------------------------------------------------------- default rules
# Policy-consistent fallbacks for a condition a playbook still misses after its repair round. They are
# generic on purpose; a backfilled rule is marked in its notes and in the run trace. PRODUCT IP draft.

DEFAULT_BRANCHES: dict[str, tuple[str, str, str]] = {
    "stuck": ("give_hint", "Let's take a step back. What's the simplest version of this you could solve?", "next step of the hint ladder"),
    "long_silence": ("encourage", "Take your time. Thinking out loud helps me follow your reasoning.", ""),
    "asks_clarification": ("clarify", "Good question.", "answer from the clarifications; otherwise state a reasonable, consistent assumption"),
    "asks_hint": ("give_hint", "Sure, here's a nudge.", "next step of the hint ladder only"),
    "asks_for_answer": ("decline_politely", "I'd rather see how you'd think it through. Here's a hint instead.", "never reveal the answer key"),
    "off_topic": ("redirect", "Interesting! Let's come back to the question for now.", ""),
    "seen_before": ("switch_to_reserve", "Thanks for telling me. Let's try a different one.", ""),
    "over_time": ("wrap_up_slot", "Seems like we have to move on from this one. Summarise where you got to.", ""),
    "nervous": ("encourage", "No pressure, this is practice. Walk me through whatever you're thinking.", ""),
    "wrong_approach": ("probe_deeper", "Can you check that idea against a small example?", ""),
    "partially_correct": ("ask_follow_up", "That covers part of it. Which cases might break it?", ""),
    "correct_suboptimal": ("ask_complexity", "That works. What's its complexity, and can we do better?", ""),
    "correct_optimal": ("ask_follow_up", "Nice. How would you test it, and what if the constraints changed?", ""),
    "bug_in_code": ("ask_dry_run", "Let's dry-run your code on a small input.", ""),
    "skips_requirements": ("clarify", "Before we design, what requirements and scale should we target?", ""),
    "shallow_design": ("probe_deeper", "Let's go deeper on one component. How does it behave under load?", ""),
    "ignores_scale": ("probe_deeper", "What changes at ten times the traffic?", ""),
    "strong_design": ("ask_follow_up", "Good. What are the main trade-offs, and how would it fail?", ""),
    "vague_answer": ("probe_deeper", "Can you walk me through one specific example?", ""),
    "no_result": ("probe_deeper", "What was the outcome, and how did you know?", ""),
    "only_we": ("probe_deeper", "What was your own part in that?", ""),
    "inconsistent": ("clarify", "Help me connect that with what you mentioned earlier.", ""),
    "strong_story": ("ask_follow_up", "Great example. What would you do differently next time?", ""),
}

# The same fallbacks in a round pack's own manner, where the generic line would break that pack's rules (praise or a verdict the
# behavioural and design packs forbid, a hint where an assessment gives none, a coding ask in a design round). Keyed by the slot's round
# type first, then by its family; a condition a pack does not list keeps the generic rule above. PRODUCT IP draft.
_BEHAVIOURAL_DEFAULTS: dict[str, tuple[str, str, str]] = {
    "stuck": ("give_hint", "Any real example works, from college, an internship or a team project. Even a small one.",
              "next narrowing step: what kind of example fits; never suggest a story"),
    "long_silence": ("reframe", "It can be something small, from college or a project.",
                     "only when a nudge is ordered: the plainer, narrower version of the same question; silence while they think gets nothing"),
    "asks_clarification": ("clarify", "Any real situation of your own counts, from work, college or a project.",
                           "say only what kind of example fits; never supply facts about their past"),
    "asks_hint": ("give_hint", "It can be from college, an internship or a team project. A small example counts.",
                  "next narrowing step: what kind of example fits; never suggest a story"),
    "asks_for_answer": ("decline_politely", "There's no right answer here. I'd like a real example from your own experience.",
                        "never describe what a strong answer looks like"),
    "off_topic": ("redirect", "Okay. Let's come back to the question.", ""),
    "over_time": ("wrap_up_slot", "Okay. Let's leave that one there.", "let them finish the answer they are giving, then move on"),
    "nervous": ("reframe", "Even a small example works.",
                "a plainer, narrower version of the same question; never reassurance about how they are doing"),
    "strong_story": ("ask_follow_up", "Okay. What would you do differently next time?", ""),
}

_DESIGN_DEFAULTS: dict[str, tuple[str, str, str]] = {
    "asks_clarification": ("clarify", "Sure.", "answer from the clarifications; otherwise state a reasonable, consistent assumption"),
    "off_topic": ("redirect", "Okay. Let's come back to the design for now.", ""),
    "asks_for_answer": ("decline_politely", "I'd rather hear how you'd approach it. What would you weigh first?", "never reveal the expected design"),
    "over_time": ("wrap_up_slot", "Seems like we have to move on from this one. What's the main trade-off in what you have, and what would you do next?", ""),
}

PACK_DEFAULT_BRANCHES: dict[str, dict[str, tuple[str, str, str]]] = {
    "behavioural": _BEHAVIOURAL_DEFAULTS,
    "system-design": {
        **_DESIGN_DEFAULTS,
        "stuck": ("give_hint", "Let's take a step back. What does the simplest version of this system need to do?",
                  "next step of the hint ladder: a dimension they skipped, never a component"),
        "strong_design": ("ask_follow_up", "Okay. What are the main trade-offs, and how would it fail?", ""),
    },
    "lld": {
        **_DESIGN_DEFAULTS,
        "stuck": ("give_hint", "Let's take a step back. What are the main things this system has to keep track of?",
                  "next step of the hint ladder: a missing responsibility or entity, never a class diagram or a pattern"),
        "wrong_approach": ("probe_deeper", "Walk me through one flow end to end with that design.", ""),
        "partially_correct": ("ask_follow_up", "Which requirement does this not handle yet?", ""),
        "correct_suboptimal": ("probe_deeper", "What happens to this design when a second kind comes in?", ""),
        "correct_optimal": ("ask_follow_up", "Okay. Now a new requirement comes in. What changes?", "the extensibility follow-up, chosen from their own design"),
        "bug_in_code": ("ask_dry_run", "Walk me through what this class does when that call comes in.", "point at where it shows, never the fix; ignore syntax slips"),
    },
    # A quiet proctor: no help, no verdict and no question about the solution (the pack's own lines).
    "online-assessment": {
        "stuck": ("encourage", "In the assessment you'd be on your own here; give it your best go.", "only if they ask for help; no approach, no hint"),
        "long_silence": ("encourage", "Carry on.", "only if they speak to you: a silent, working candidate is left alone"),
        "asks_clarification": ("clarify", "The statement and its examples show that.", "point at the statement, or one plain sentence of what the words say; no approach"),
        "asks_hint": ("decline_politely", "In the assessment you'd be on your own here; give it your best go.", "no help in this round"),
        "asks_for_answer": ("decline_politely", "I can't give that here; give it your best go.", "never reveal the answer key; nothing is offered instead"),
        "off_topic": ("redirect", "Let's keep to the problems for now.", ""),
        "over_time": ("wrap_up_slot", "It's time to move on from this one.", ""),
        "nervous": ("encourage", "That's fine. Carry on when you're ready.", "no reassurance about how they are doing and no help"),
        "wrong_approach": ("encourage", "Carry on.", "the proctor never comments on or asks about their solution: say nothing unless they asked you something"),
        "partially_correct": ("encourage", "Carry on.", "the proctor never comments on or asks about their solution: say nothing unless they asked you something"),
        "correct_suboptimal": ("encourage", "Carry on.", "the proctor never comments on or asks about their solution: say nothing unless they asked you something"),
        "correct_optimal": ("encourage", "Carry on.", "the proctor never comments on or asks about their solution: say nothing unless they asked you something"),
        "bug_in_code": ("encourage", "Carry on.", "the proctor never points at a bug or a mistake, not even by asking about it"),
    },
}


def default_branch(condition: str, round_type: str | None = None) -> tuple[str, str, str]:
    """The fallback rule (action, say, notes) for a condition, in the manner of the slot's round: the pack's own where the generic one
    would break its rules (looked up by the exact round type, then by its family), else the generic one. A pinned action stays pinned."""
    for key in (round_type, FAMILY_OF_ROUND.get(round_type or "")):
        rule = PACK_DEFAULT_BRANCHES.get(key or "", {}).get(condition)
        if rule:
            pinned = PINNED_ACTIONS.get(condition)
            return (pinned, rule[1], rule[2]) if pinned and rule[0] != pinned else rule
    return DEFAULT_BRANCHES[condition]


# ---------------------------------------------------------------- arc

PHASES = ("greeting", "small_talk", "framing", "candidate_intro", "core", "candidate_questions", "wrap_up")
Phase = Literal["greeting", "small_talk", "framing", "candidate_intro", "core", "candidate_questions", "wrap_up"]
UNSCORED_PHASES = frozenset({"greeting", "small_talk", "framing", "wrap_up"})

# ---------------------------------------------------------------- run stages (spec §6) and friendly labels (§9.1)

STAGES = ("context", "selection", "answer_keys", "persona", "personalization", "playbooks", "policies", "validate")

STAGE_LABELS = {
    "context": "Context",
    "selection": "Problem selection",
    "answer_keys": "Answer keys",
    "persona": "Persona and arc",
    "personalization": "Personalization",
    "playbooks": "Playbooks",
    "policies": "Policies",
    "validate": "Assemble and validate",
}

# ---------------------------------------------------------------- failure codes (spec §12)

FAILURE_CODES = ("round_not_found", "not_enough_problems", "answer_key_failed", "playbook_failed",
                 "llm_unavailable", "validation_failed", "timeout", "cancelled", "interrupted", "internal_error")
