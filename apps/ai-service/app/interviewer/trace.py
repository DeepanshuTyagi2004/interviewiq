"""Replay a live interview's decisions (spec §9.3):
    .venv/bin/python -m app.interviewer.trace <session_id>
    .venv/bin/python -m app.interviewer.trace --file RECORD.json [--findings-only]      (a saved run record: no Mongo, no network)
    .venv/bin/python -m app.interviewer.trace --file RECORD.json --cost --findings-only  (what the round cost, then the findings)
Prints every turn with its decision, orders, guard blocks, tool calls and timings, and every brief. An interviewer turn shows
what was meant; when the voice reported otherwise it also shows what the candidate heard: "(never played)" for a turn dropped
before its audio started, and a HEARD line with the part played of a turn that was cut off. It ends with a FINDINGS section: every finding of
`tracecheck.check_record` over the run (check, seq, severity, detail), and the exit status is 1 when any finding is a `fail` (0 otherwise).
A run that stored its cost (cost.py: model usage per role, speech-to-text seconds, voice characters, room minutes and an estimate from the price
table in settings) has a COST section before the findings; `--cost` prints one for any record, derived from its turns and briefs when it stored none."""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.db import mongo
from app.interviewer import cost as round_cost
from app.interviewer.store import MongoStore
from app.interviewer.tracecheck import check_record


def render(run: dict[str, Any] | None, turns: list[dict[str, Any]], briefs: list[dict[str, Any]]) -> list[str]:
    if run is None:
        return ["no live run for this session"]
    lines = [f"run {run['session_id']} started {run.get('started_at')} ended {run.get('ended_at', '-')} "
             f"reason {run.get('end_reason', '-')}"]
    events = [(t.get("at", 0.0), "turn", t) for t in turns] + [(b.get("at", 0.0), "brief", b) for b in briefs]
    for _, kind, doc in sorted(events, key=lambda e: (e[0], e[1] != "turn")):
        if kind == "brief":
            brief, outcome = doc.get("brief", {}), doc.get("outcome", {})
            lines.append(f"  BRIEF (position {brief.get('for_position')}): {brief.get('goal', '')}"
                         + (" [stale]" if outcome.get("stale") else "")
                         + (f" applied={len(outcome.get('applied', []))} dropped={len(outcome.get('dropped', []))}" if outcome else "")
                         + (" (" + ", ".join([f"latency {doc['latency_ms']}ms", *(doc.get("triggers") or [])]) + ")" if doc.get("latency_ms") is not None else ""))
            continue
        if doc.get("speaker") == "candidate":
            lines.append(f"#{doc['seq']} CANDIDATE: {doc.get('text', '')}")
            if doc.get("addressed"):
                ad = doc["addressed"]
                detail = f"{ad.get('source')} {ad.get('confidence') or 0:.2f}" + (f", {ad['ms']} ms" if ad.get("ms") is not None else "")
                lines.append(f"    addressed: {ad.get('result')} ({detail})" + (", direct-only" if ad.get("direct_only") else "")
                             + (f", volume {ad['volume']}" if ad.get("volume") else "") + (f" ({ad['level_db']} dBFS)" if ad.get("level_db") is not None else ""))
            continue
        if doc.get("speaker") == "event":
            lines.append(f"#{doc['seq']} EVENT: {doc.get('text', '')}")
            continue
        decision = doc.get("decision") or {}
        # The first two are the run's own clock; the rest are LiveKit's pipeline metrics (endpointing and the final transcript are the
        # candidate's side of the pause before this reply; e2e is the end of their speech to the first audio).
        timing = ", ".join(f"{label} {doc[key]}ms" for label, key in (
            ("first token", "first_token_ms"), ("first audio", "first_audio_ms"), ("endpointing", "endpointing_ms"),
            ("stt", "stt_final_ms"), ("tts", "tts_ttfb_ms"), ("e2e", "e2e_ms")) if doc.get(key) is not None)
        if doc.get("eot_probability") is not None and doc.get("eot_threshold") is not None:
            # The turn detector's score for the candidate's turn: under the threshold it read the turn as unfinished.
            timing += (", " if timing else "") + f"eot {doc['eot_probability']:.2f}/{doc['eot_threshold']:.2f}"
        lines.append(f"#{doc['seq']} INTERVIEWER: {doc.get('text', '')}"
                     + (f"  [{decision.get('condition')} → {decision.get('action')}: {decision.get('reason')}]" if decision else "")
                     + (f"  ({timing})" if timing else "") + ("  (interrupted)" if doc.get("interrupted") else "")
                     + ("  (never played)" if doc.get("spoken") is False else ""))
        if doc.get("cut_off"):
            lines.append(f"    HEARD (cut off): {doc.get('heard', '')}")
        if doc.get("change_decision"):
            cd = doc["change_decision"]
            lines.append(f"    change {cd.get('action')} via {cd.get('source')} ({cd.get('ms')} ms; allowed {cd.get('allowed')}): {cd.get('why', '')}")
        lines += [f"    order [{o['kind']}] {o['text']}" for o in doc.get("orders", [])]
        lines += [f"    blocked ({b['rule']}): {b['sentence']}" for b in doc.get("blocked", [])]
        lines += [f"    tool {c['name']} {c.get('arguments')} → {c.get('result')}" for c in doc.get("tool_calls", [])]
        if (doc.get("activity") or {}).get("text"):
            lines += [f"    {line}" for line in doc["activity"]["text"].split("\n")]
        if doc.get("error"):
            lines.append(f"    error: {doc['error']}")
    return lines


def session_record(run: dict[str, Any] | None, turns: list[dict[str, Any]], briefs: list[dict[str, Any]]) -> dict[str, Any]:
    """A real session wrapped like a rehearsal record for the trace checks: its turns and briefs, and from the run's last checkpoint the plan's parts (with their
    clock, hint step and ended_by), the flow log, the director's signals, the gave-up parts, the granted extensions, the plan changes and the outline's promises.
    The blueprint's arc is not in the run document (only its id), so `outline_not_in_plan` runs on the parts alone for a real session."""
    run = run or {}
    cp = run.get("checkpoint") or {}
    return {"session_id": run.get("session_id"), "started_at": run.get("started_at"), "ended_at": run.get("ended_at"), "shape_id": run.get("shape_id", "classic"),
            "turns": turns, "briefs": briefs, "items": cp.get("items") or [], "flow_log": cp.get("flow_log") or [], "follow_ups": cp.get("follow_ups") or {},
            "end_reason": run.get("end_reason"), "promises": cp.get("promises"), "signals": cp.get("signals") or {}, "gave_up_items": cp.get("gave_up_items") or [],
            "cut_ins": run.get("cut_ins") or [], "extensions": cp.get("extensions") or {}, "plan_changes": cp.get("plan_changes") or [], "board_summary": (run.get("mirror") or {}).get("board_summary") or "",
            # What the round cost (a cost record, never a score): written at the end, and on every checkpoint so a crashed round keeps it.
            **({"cost": c} if isinstance(c := run.get("cost") or cp.get("cost"), dict) else {})}


def findings_section(record: dict[str, Any]) -> tuple[list[str], int]:
    """The FINDINGS lines of a record and how many of them are fails."""
    findings = check_record(record)
    fails = sum(1 for f in findings if f["severity"] == "fail")
    lines = ["", f"FINDINGS: {fails} fail, {len(findings) - fails} other ({len(findings)} in all)"]
    lines += [f"  {f['check']:<29} seq {f['seq']:>4}  {f['severity'].upper():<5} {f['detail']}" for f in findings]
    return lines, fails


def render_record(record: dict[str, Any]) -> list[str]:
    run = {"session_id": record.get("session_id", "-"), "started_at": record.get("started_at"), "ended_at": record.get("ended_at"), "end_reason": record.get("end_reason")}
    return render(run, record.get("turns") or [], record.get("briefs") or [])


async def timeline(session_id: str, store: MongoStore | None = None) -> list[str]:
    s = store or MongoStore()
    return render(await s.load_run(session_id), await s.turns(session_id), await s.briefs(session_id))


async def load_session_record(session_id: str, store: MongoStore | None = None) -> dict[str, Any] | None:
    s = store or MongoStore()
    run = await s.load_run(session_id)
    return None if run is None else session_record(run, await s.turns(session_id), await s.briefs(session_id))


async def _main(session_id: str, findings_only: bool = False, cost: bool = False) -> int:
    await mongo.connect(get_settings())
    try:
        record = await load_session_record(session_id)
    finally:
        await mongo.close()
    if record is None:
        print("no live run for this session")
        return 1
    return report(record, findings_only, cost)


def cost_section(record: dict[str, Any], prices: Any = None) -> list[str]:
    """The COST lines of a record: its stored cost block re-priced with today's price table, or an estimate derived from its turns and briefs
    when it stored none. Never raises: a record this cannot read has a one-line section saying so."""
    try:
        if prices is None:
            try:
                prices = round_cost.Prices.from_settings(get_settings())
            except Exception:  # noqa: BLE001 - `--file` runs with no environment: the list prices
                prices = round_cost.Prices()
        return ["", "COST"] + ["  " + line for line in round_cost.lines(round_cost.cost_of_record(record, prices))]
    except Exception as exc:  # noqa: BLE001
        return ["", f"COST: not available ({type(exc).__name__})"]


def report(record: dict[str, Any], findings_only: bool = False, cost: bool = False) -> int:
    """Print the round (unless `findings_only`), its COST (when asked for, or when the run stored one and the whole round is printed) and its
    FINDINGS; the exit status: 1 when any finding fails."""
    lines, fails = findings_section(record)
    show_cost = cost or (not findings_only and isinstance(record.get("cost"), dict))
    print("\n".join(([] if findings_only else render_record(record)) + (cost_section(record) if show_cost else []) + lines))
    return 1 if fails else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Replay a live interview and check it.")
    parser.add_argument("session_id", nargs="?", help="a live session's id (reads Mongo)")
    parser.add_argument("--file", help="a saved run record (JSON) to check instead: no Mongo, no network")
    parser.add_argument("--findings-only", action="store_true", help="print only the FINDINGS section")
    parser.add_argument("--cost", action="store_true", help="print what the round cost (stored, or derived from the turns and briefs)")
    args = parser.parse_args(argv)
    if args.file:
        try:
            record = json.loads(Path(args.file).read_text())
        except (OSError, ValueError) as exc:
            print(f"cannot read {args.file} as JSON: {exc}", file=sys.stderr)
            return 2
        if not isinstance(record, dict) or not isinstance(record.get("turns"), list):
            print(f"{args.file} is not a run record (a JSON object with a 'turns' list): nothing to check", file=sys.stderr)
            return 2
        return report(record, args.findings_only, args.cost)
    if not args.session_id:
        parser.error("give a session id or --file RECORD.json")
    return asyncio.run(_main(args.session_id, args.findings_only, args.cost))


if __name__ == "__main__":
    sys.exit(main())
