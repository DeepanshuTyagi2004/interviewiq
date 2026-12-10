"""Offline replay of the live round 03bc5a6f's CANDIDATE side through the CURRENT conductor, talker and run (round-2 review, 2026-12-10).

The candidate's words and the gaps between them come from tests/interviewer/fixtures/live_03bc5a6f.json. The interviewer's words are scripted from the recorded
interviewer turns: when the talker asks the model for a reply, the fake chat finds the candidate's latest words in the request and answers with the sentences and
tool calls the old model gave to those same words (a line it never heard before gets `<silent>`). The director is a fake that, while problem 1 is current, briefs
"struggling" and a move_on every time it is asked (the 03bc director ordered the move at 460 s of 900). Nothing here calls a network or sleeps.
What it does NOT cover: the real blueprint (a fixture two-problem DSA blueprint of the same shape stands in), the voice (no audio, endpointing, cut-ins or
loudness), typed code and pointer activity (the fixture has none), and the recorded model's later turns, which diverge once the new code behaves differently."""
from __future__ import annotations

import asyncio
import collections
import json
import re
from pathlib import Path
from typing import Any

from app.interviewer import simulate
from app.interviewer.llm import StreamEvent, ToolCall
from tests.interviewer.fakes import FakeChat, say
from tests.interviewer.fixtures import blueprint, context

FIXTURE = Path(__file__).parent / "fixtures" / "live_03bc5a6f.json"
SECONDS_PER_LINE = 1.0


def round_blueprint() -> dict[str, Any]:
    """Two DSA problems with 15-minute timeboxes and hint ladders: a 30-minute round like the recorded one (arc: greeting, intro, core, questions, wrap-up)."""
    bp = blueprint()
    bp["round"]["duration_mins"] = 30
    for s in bp["slots"]:
        s["timebox_mins"] = 15
    for a in bp["arc"]:
        if a["phase"] == "core":
            a["timebox_mins"] = 30
    return bp


def recorded() -> dict[str, Any]:
    return json.loads(FIXTURE.read_text())


def candidate_lines(record: dict[str, Any], upto_seq: int = 10**6) -> list[tuple[int, float, str]]:
    return [(t["seq"], t["at"], t["text"]) for t in record["turns"] if t["speaker"] == "candidate" and t["seq"] <= upto_seq]


def script_lines(record: dict[str, Any], upto_seq: int = 10**6) -> list[str]:
    """Candidate lines with `#wait` for the real gap between their turns (each line itself takes SECONDS_PER_LINE)."""
    out, prev = [], None
    for _, at, text in candidate_lines(record, upto_seq):
        if prev is not None and at - prev - SECONDS_PER_LINE > 0:
            out.append(f"#wait {at - prev - SECONDS_PER_LINE:.2f}")
        out.append(text)
        prev = at
    return out


def replies_by_candidate_text(record: dict[str, Any]) -> dict[str, collections.deque]:
    """candidate text -> the recorded interviewer turns that answered it, in order (an empty/never-played reply is a turn the voice cut: scripted silent)."""
    by_text: dict[str, collections.deque] = collections.defaultdict(collections.deque)
    turns = record["turns"]
    for n, t in enumerate(turns):
        if t["speaker"] != "candidate":
            continue
        nxt = next((x for x in turns[n + 1:] if x["speaker"] in ("interviewer", "candidate")), None)
        if nxt is not None and nxt["speaker"] == "interviewer":
            by_text[t["text"]].append(nxt)
    return by_text


class ReplayChat(FakeChat):
    """The talker's model: the recorded interviewer words for the candidate's latest words."""

    def __init__(self, record: dict[str, Any], clocks: list) -> None:
        super().__init__([], [])
        self.replies = replies_by_candidate_text(record)
        self.clocks = clocks
        self.stamps: list[tuple[float, list[str]]] = []          # (seconds into the round, the tool names offered) per request

    async def stream(self, messages, tools=None, max_tokens=400):
        offered = [t["function"]["name"] for t in tools or []]
        start = self.clocks[0].START if self.clocks else 0.0
        self.stamps.append(((self.clocks[0]() - start) if self.clocks else 0.0, offered))
        self.calls.append(messages)
        self.tools_seen.append(offered)
        last = next((m["content"] for m in reversed(messages) if m["role"] == "user" and isinstance(m["content"], str)), "")
        queue = self.replies.get(last.strip()) or collections.deque()
        turn = queue.popleft() if len(queue) > 1 else (queue[0] if queue else None)
        # A model can only call the tools it is offered: the recorded calls the new menu no longer offers (next_item before the think floor) are not made.
        calls = tuple((c["name"], c.get("arguments") or {}) for c in (turn or {}).get("tool_calls") or [] if c["name"] in offered)
        events = say("<silent>") if turn is None else say(*([turn["text"]] if turn["text"].strip() else []), tools=calls)
        for event in events:
            await asyncio.sleep(0)
            yield event


class ReplayDirector(FakeChat):
    """While the position is problem 1 the director briefs "struggling" and a move_on, as the 03bc director did at 460 s."""

    def __init__(self) -> None:
        super().__init__([], [])
        self.asked = 0

    async def json(self, messages, schema_name, schema, max_tokens=3000, **kw):
        self.asked += 1
        text = " ".join(m["content"] for m in messages if isinstance(m["content"], str))
        position = int((re.findall(r'"position":\s*(\d+)', text) or ["0"])[-1])
        brief = {"for_position": position, "goal": "move on", "problem_signal": "struggling", "plan_changes": [{"op": "move_on", "target": "core-1"}]}
        return brief, {"total_tokens": 5}


async def replay(monkeypatch, upto_seq: int = 10**6) -> tuple[Any, ReplayChat, ReplayDirector, list[str]]:
    """Run the candidate's side of the round through simulate.simulate; returns the run, the talker chat, the director and the printed transcript."""
    clocks: list = []

    class RecordingClock(simulate.SimClock):
        def __init__(self) -> None:
            super().__init__()
            clocks.append(self)

    monkeypatch.setattr(simulate, "SimClock", RecordingClock)
    rec = recorded()
    chat, director, printed = ReplayChat(rec, clocks), ReplayDirector(), []
    ctx = context()
    run = await simulate.simulate(round_blueprint(), ctx, script_lines(rec, upto_seq), chat, director, seconds_per_line=SECONDS_PER_LINE, out=printed.append,
                                  addressed_mode="off")
    return run, chat, director, printed


def run_record(run: Any) -> dict[str, Any]:
    """The replayed run as a record for `tracecheck.check_record` (what scripts/rehearse_flow.record_of keeps, from the same run)."""
    store = run.d.store
    return {"shape_id": "classic", "round_type": "dsa", "turns": store.turns, "briefs": store.briefs, "cut_ins": list(run.cut_ins),
            "arc": [(a["phase"], a.get("timebox_mins"), a.get("style", "")) for a in round_blueprint()["arc"]], "probes": [],
            "items": [{k: getattr(i, k, None) for k in ("item_id", "kind", "phase", "status", "turns", "ended_by", "origin", "title", "max_seconds", "started_at", "ended_at", "hint_step", "coded", "slot_id")}
                      for i in run.conductor.items],
            "flow_log": run.conductor.flow_log, "end_reason": run.conductor.end_reason, "signals": dict(run.conductor.signals),
            "gave_up_items": sorted(run.conductor.gave_up_items), "extensions": dict(run.conductor.extensions), "plan_changes": list(run.conductor.plan_changes),
            "promises": dict(run.conductor.promises), "follow_ups": run.conductor.follow_ups, "clock_start": simulate.SimClock.START}
