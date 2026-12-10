"""The director's brief (spec §5.2): the structured output the background LLM writes every few turns."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _M(BaseModel):
    model_config = ConfigDict(extra="ignore")


class NextMove(_M):
    action: str = ""
    detail: str = ""


class PlanChange(_M):
    # move_on / extend / wrap_up (decided 2026-10-17): timings are guidance and the director decides when a part, or the round, ends.
    op: Literal["reorder", "skip", "use_reserve", "insert_filler", "add_follow_up", "move_on", "extend", "wrap_up"]
    target: str = ""
    before: str = ""
    replace: str = ""
    question: str = ""
    skill: str = ""
    sound_answer: str = ""
    text: str = ""
    reason: str = ""
    minutes: int = 0                     # extend: how much longer the current part may run


class EvidenceNote(_M):
    item_id: str
    signal: str
    observation: str
    turn_ids: list[int] = Field(default_factory=list)


class Conduct(_M):
    concern: Literal["none", "warn", "end"] = "none"
    reason: str = ""


class LeakReview(_M):
    revealed_too_much: bool = False
    detail: str = ""


class Brief(_M):
    for_position: int
    goal: str = ""
    next_move: NextMove = Field(default_factory=NextMove)
    plan_changes: list[PlanChange] = Field(default_factory=list)
    tone: str = ""
    evidence: list[EvidenceNote] = Field(default_factory=list)
    summary: str = ""
    # How the current problem is going, in the director's judgement: "strong" (clear approach, working code, handles probes), "adequate",
    # "struggling" (needed repeated hints, no working approach, lost). "unknown" until there is something to judge.
    problem_signal: Literal["strong", "adequate", "struggling", "unknown"] = "unknown"
    # The candidate's CURRENT approach to the problem, in one short sentence (what they are doing now, not what they tried and dropped), and whether it can
    # work: "yes" (viable, or close: follow it), "no" (a dead end they should be steered off), "unknown". The talker follows a viable approach instead of
    # re-asking about one they abandoned (03bc5a6f seq 115-127: two pointers on a doubled array was the right road, "what does one call return" came four times).
    approach: str = Field(default="", description="the candidate's current approach, one sentence; empty if none yet")
    approach_viable: Literal["yes", "no", "unknown"] = "unknown"
    conduct: Conduct = Field(default_factory=Conduct)
    leak_review: LeakReview = Field(default_factory=LeakReview)


BRIEF_SCHEMA = Brief.model_json_schema()
