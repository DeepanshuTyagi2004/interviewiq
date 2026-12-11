"""Judge finished blueprints the way a senior interviewer would (docs/superpowers/specs/2026-10-07-interview-blueprint-design.md).

  .venv/bin/python scripts/judge_blueprints.py [--since 2026-10-08T10:00] [--limit 40] [--concurrency 4] [--out DIR]
      [--model deepseek/deepseek-v4.1-flash-1017] [--engine llm|jev] [--compare PATH/judge.json]

Read-only over `blueprint_runs` (bench runs by default; --sessions judges booked sessions' runs instead). For each
completed run, the judge model reads the whole blueprint as a {company} interviewer for that role and level, scores it on
fixed dimensions, walks a strong, an average and a struggling candidate through its branches, and lists defects
with where they are and how to fix them. Writes judge.md (tables + every defect) and judge.json to --out.
The structural audit (`apps/api/scripts/dev/bench-blueprints.ts`) checks shape; this checks whether it would feel
like a real interview. Needs OPENROUTER_API_KEY. --model lists OpenRouter models to try in order (a busy model
answers 503); each verdict records which model judged it, since scores from different models are not directly comparable.
--engine jev is a quick screen on the Decisions API (Jev; needs OPENROUTER_API_KEY): scores only, no walkthroughs or defects.
--compare (parsed at startup; refused if it is the judge.json being written; jev defaults --out to .blueprint-judge-jev) prints Jev's mean absolute error against an earlier LLM judge.json, joined on run_id. The rubric is a PRODUCT IP draft.
"""
from __future__ import annotations

import asyncio
import collections
import json
import os
import sys
from datetime import datetime, timezone

from pydantic import BaseModel, Field, ValidationError

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # run from anywhere: `app` is the sibling package
from app.blueprint.shapes import shape_by_id  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.db import mongo  # noqa: E402
from app.llm.client import LLMError  # noqa: E402
from app.evaluation.graders import EVAL_ROUTING  # noqa: E402
from app.interviewer.llm import LLMUnavailable, OpenRouterChat  # noqa: E402
from app.gates.judge import JUDGE_QUESTIONS, compare, compare_target_ok, verdict_from  # noqa: E402
from app.llm.decisions import (MAX_STATE_BYTES, DecisionsUnavailable, close_shared_decisions_client,  # noqa: E402
                               state_bytes, shared_decisions_client)

DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash-1017"
JUDGE_MAX_TOKENS = 16000
JUDGE_TIMEOUT_S = 240

DIMENSIONS = {
    "realism": "Would a candidate believe this is the company's real interview for this round (format, question choice, tone)?",
    "level_fit": "Are the questions, expectations and scenarios right for this level (a fresher is not asked to lead teams)?",
    "company_fit": "Does it stay inside this company (no other company's name, principles or values) and use what is known about it?",
    "candidate_grounding": "Does it use only real facts about the candidate (no invented employer, project or domain)?",
    "branch_logic": "Does every branch's action and line fit its condition, so the live interviewer reacts the way a good human would?",
    "hints": "Do hint ladders escalate gently, help without giving the answer away, and stay correct?",
    "answer_key": "Are the answer keys correct (approaches, complexity, must-cover points) and useful for grading?",
    "spoken_naturalness": "Do openings, transitions and lines sound like a person speaking, not a document?",
    "flow_and_timing": "Do phases, timeboxes, reserves and the order of questions make a coherent session?",
    "persona_fits_shape": "The interviewer's manner (persona style and disposition) fits the round's shape: brisk for a round that goes straight to the work, warm for one that opens with a longer chat.",
    "round_fit": "Do the interviewer's rules, persona and questions fit this round type (a design round never asks for code, a behavioural round probes the candidate's own examples deeply, an online assessment gives no hints)?",
}

SYSTEM = (
    "You are a senior software engineer who has conducted hundreds of real interviews at the company named below, "
    "for this role and level, and you train other interviewers. You review a MOCK interview blueprint: the plan an AI "
    "interviewer will follow live (persona, timed arc, questions, playbooks with condition -> action branches, hint "
    "ladders, answer keys). Judge it strictly against what a real interview at this company feels like. Cite slot ids "
    "and phases. Long fields were shortened by the review tool (marked [abridged]); never count that as a defect. "
    "The candidate never sees problem titles or slugs, only what the interviewer says. The core phase holds the "
    "slots plus blueprint_round.deep_dive_mins, the time for the personalization's resume probes and round questions "
    "(they are asked live in that time, not as slots); reserves are used when a core question is skipped or already known, or the candidate finishes early. "
    "Respond with VALID JSON ONLY: one object, no markdown."
)


class Dim(BaseModel):
    score: int = Field(ge=1, le=5)
    why: str


class Walk(BaseModel):
    candidate: str
    path: str
    breaks: list[str] = Field(default_factory=list)


class Defect(BaseModel):
    severity: str
    where: str
    issue: str
    fix: str


class Verdict(BaseModel):
    overall: int = Field(ge=1, le=5)
    verdict: str
    dimensions: dict[str, Dim]
    walkthroughs: list[Walk] = Field(default_factory=list)
    defects: list[Defect] = Field(default_factory=list)


def _arg(name: str, default: str | None = None) -> str | None:
    args = sys.argv[1:]
    return args[args.index(name) + 1] if name in args and args.index(name) + 1 < len(args) else default


def _cut(value, n: int):
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
    return text if len(text) <= n else text[:n] + "…"


def _abridge(value, text: int = 500, items: int = 10):
    """Shorten long fields for the judge without breaking structure (cutting a JSON string mid-way made the judge
    report "truncated keys" and "escaping bugs" that were the tool's, not the blueprint's)."""
    if isinstance(value, str):
        return value if len(value) <= text else value[:text] + " [abridged]"
    if isinstance(value, list):
        out = [_abridge(v, text, items) for v in value[:items]]
        return out + ([f"[+{len(value) - items} more, abridged]"] if len(value) > items else [])
    if isinstance(value, dict):
        return {k: _abridge(v, text, items) for k, v in value.items()}
    return value


def view(run: dict) -> dict:
    """What the judge sees: the inputs that shaped the blueprint, then the blueprint itself (abridged keys)."""
    req, bp = run.get("request") or {}, run.get("blueprint") or {}
    prof = req.get("candidate_profile") or {}
    slots = []
    for s in bp.get("slots") or []:
        p, key = s.get("problem") or {}, (s.get("answer_key") or {}).get("key") or {}
        c = p.get("content") or {}
        solution = key.get("reference_solution") or {}
        key = {k: v for k, v in key.items() if k != "reference_solution"}
        if solution:
            key["reference_solution"] = {"language": solution.get("language"), "entry_point": solution.get("entry_point"),
                                         "verified_against_examples": solution.get("verified_against_examples"),
                                         "code": "[omitted from this review: executed against the problem's examples]"}
        slots.append({
            "slot_id": s.get("slot_id"), "kind": s.get("kind"), "purpose": s.get("purpose"), "timebox_mins": s.get("timebox_mins"),
            "problem": {"title": p.get("title"), "difficulty": p.get("difficulty"),
                        "statement": _cut(c.get("statement") or c.get("prompt") or c.get("question") or "", 900)},
            "ask": s.get("ask"), "hint_ladder": s.get("hint_ladder"), "branches": s.get("branches"),
            "probes": s.get("probes"), "follow_ups": s.get("follow_ups"), "expectations": s.get("expectations"),
            "answer_key": _abridge(key),
        })
    return {
        "company": (req.get("session") or {}).get("company"), "role": (req.get("session") or {}).get("role"),
        "level": (req.get("session") or {}).get("level"),
        "job_description": _cut(req.get("job_description"), 700), "round": req.get("round"),
        "candidate": {k: prof.get(k) for k in ("headline", "level", "years_experience", "skills", "education") if prof.get(k)}
        | {"projects": [x.get("name") for x in prof.get("projects") or []],
           "experience": [f"{x.get('title')} at {x.get('company')}" for x in prof.get("experience") or []],
           "coding": prof.get("coding")},
        "blueprint_round": bp.get("round"),   # incl. deep_dive_mins: the HM resume/round-question time outside the slots
        "shape": {"id": bp.get("shape_id", "classic"), "about": shape_by_id(bp.get("shape_id")).about},
        "persona": bp.get("persona"), "arc": bp.get("arc"), "personalization": bp.get("personalization"),
        "briefing_shown_to_candidate": bp.get("briefing"), "slots": slots,
    }


def prompt(v: dict) -> str:
    dims = "\n".join(f'    "{k}": {{"score": 1-5, "why": "<one or two sentences: {q}>"}},' for k, q in DIMENSIONS.items())
    return (
        f"Blueprint under review:\n{json.dumps(v, ensure_ascii=False, default=str)}\n\n"
        "Return exactly:\n{\n"
        '  "overall": <1-5: 5 = indistinguishable from a strong real interviewer at this company, 3 = usable but clearly '
        "artificial in places, 1 = would mislead or confuse the candidate>,\n"
        '  "verdict": "<one sentence>",\n  "dimensions": {\n' + dims + "\n  },\n"
        '  "walkthroughs": [\n'
        '    {"candidate": "strong", "path": "<how the session unfolds for a well-prepared candidate, slot by slot: which '
        'branches fire, whether reserves and follow-ups are used, what is said>", "breaks": ["<moments where the blueprint '
        'gives no guidance, wrong guidance or something a real interviewer would never say>"]},\n'
        '    {"candidate": "average", "path": "...", "breaks": ["..."]},\n'
        '    {"candidate": "struggling", "path": "<stuck, asks for the answer, goes quiet, gets nervous>", "breaks": ["..."]}\n'
        "  ],\n"
        '  "defects": [{"severity": "high|medium|low", "where": "<slot id / phase / persona / personalization>", '
        '"issue": "<what is wrong, quoting the text>", "fix": "<what the blueprint or its prompt should do instead>"}]\n'
        "}\n"
        "high = a candidate would notice it is wrong or unrealistic, or grading would be wrong; medium = noticeably "
        "artificial; low = polish. List every defect you find; an empty list means you found none."
    )


async def judge(llms: list[OpenRouterChat], run: dict) -> dict:
    v = view(run)
    head = {"run_id": run["run_id"], "company": run.get("company"), "level": run.get("level"),
            "round_type": run.get("round_type"), "candidate": run.get("candidate_label"),
            "duration_ms": run.get("duration_ms")}
    error = "no model answered"
    for llm in llms:
        for attempt in (1, 2):
            try:
                messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt(v)}]
                data, _usage = await llm.json(messages, "blueprint_judge", Verdict.model_json_schema(), JUDGE_MAX_TOKENS)
                return {**head, "judge_model": llm.model, **Verdict.model_validate(data).model_dump()}
            except (LLMError, LLMUnavailable, ValidationError) as exc:
                error = str(exc)[:300]
    return {**head, "error": error}


def report(rows: list[dict], out: str, title_suffix: str = "") -> None:
    ok = [r for r in rows if "overall" in r]
    lines = [f"# Blueprint judge{title_suffix} · {datetime.now(timezone.utc).isoformat(timespec='minutes')}", "",
             f"- Runs judged: **{len(ok)}** of {len(rows)}",
             f"- Mean overall: **{sum(r['overall'] for r in ok) / max(1, len(ok)):.2f}** / 5",
             f"- Judged by: {', '.join(f'{m} ({n})' for m, n in collections.Counter(r.get('judge_model', '?') for r in ok).most_common())}", ""]
    lines += ["| Dimension | Mean |", "| --- | --- |"]
    for k in DIMENSIONS:
        vals = [r["dimensions"][k]["score"] for r in ok if k in r["dimensions"]]
        lines.append(f"| {k} | {sum(vals) / max(1, len(vals)):.2f} |")
    by_round = collections.defaultdict(list)
    for r in ok:
        by_round[r["round_type"]].append(r["overall"])
    lines += ["", "| Round type | Runs | Mean overall |", "| --- | --- | --- |"]
    lines += [f"| {k} | {len(v)} | {sum(v) / len(v):.2f} |" for k, v in sorted(by_round.items())]
    lines += ["", "## Runs", "", "| Company | Level | Round | Overall | Lowest dimensions | Verdict |", "| --- | --- | --- | --- | --- | --- |"]
    for r in sorted(ok, key=lambda r: r["overall"]):
        low = sorted(r["dimensions"].items(), key=lambda kv: kv[1]["score"])[:2]
        lowest = ", ".join("%s %d" % (k, d["score"]) for k, d in low)
        lines.append(f"| {r['company']} | {r['level']} | {r['round_type']} | {r['overall']} | {lowest} | {r['verdict']} |")
    for sev in ("high", "medium"):
        lines += ["", f"## {sev.title()} defects", ""]
        for r in ok:
            for d in r["defects"]:
                if d["severity"].lower() == sev:
                    lines.append(f"- **{r['company']} {r['level']} {r['round_type']} · {d['where']}**: {d['issue']} Fix: {d['fix']}")
    lines += ["", "## Walkthrough breaks", ""]
    for r in ok:
        for w in r["walkthroughs"]:
            for b in w["breaks"]:
                lines.append(f"- {r['company']} {r['round_type']} · {w['candidate']}: {b}")
    failed = [r for r in rows if "error" in r]
    if failed:
        lines += ["", "## Not judged", ""] + [f"- {r['run_id']}: {r['error']}" for r in failed]
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "judge.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    with open(os.path.join(out, "judge.json"), "w") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1, default=str)


def _fit(state: dict) -> dict | None:
    """Cut the longest list field (halving it) until the state fits Jev's size limit; None if it never does."""
    state = json.loads(json.dumps(state, ensure_ascii=False, default=str))
    while state_bytes(state) > MAX_STATE_BYTES:
        longest: list = []

        def walk(x):
            nonlocal longest
            if isinstance(x, list):
                if len(x) > len(longest):
                    longest = x
                for i in x:
                    walk(i)
            elif isinstance(x, dict):
                for i in x.values():
                    walk(i)

        walk(state)
        if len(longest) < 2:
            return None
        del longest[len(longest) // 2:]
    return state


async def judge_jev(client, run: dict) -> dict:
    head = {"run_id": run["run_id"], "company": run.get("company"), "level": run.get("level"),
            "round_type": run.get("round_type"), "candidate": run.get("candidate_label"),
            "duration_ms": run.get("duration_ms")}
    state = _fit(view(run))
    if state is None:
        return {**head, "error": "state too large"}
    try:
        decision = await client.decide(state, JUDGE_QUESTIONS)
    except Exception as exc:  # one row must not abort the whole gather
        return {**head, "error": f"{type(exc).__name__}: {str(exc)[:200]}"}
    v = verdict_from(decision)
    if "error" in v:
        return {**head, **v}
    return {**head, "judge_model": decision.model, "verdict": "jev quick screen", **v}


async def main() -> None:
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__)
        return
    if "--free-keys" in sys.argv:
        raise SystemExit("--free-keys is no longer an option: every judge call goes to OpenRouter (OPENROUTER_API_KEY)")
    settings = get_settings()
    jev = (_arg("--engine", "llm") or "llm") == "jev"
    if jev:
        client = shared_decisions_client(settings)
        if client is None:
            raise SystemExit("--engine jev needs OPENROUTER_API_KEY (it is empty)")
    else:
        client = None
        if not settings.openrouter_api_key:
            raise SystemExit("no key: set OPENROUTER_API_KEY")
    models = [] if jev else [m.strip() for m in (_arg("--model") or DEFAULT_MODEL).split(",") if m.strip()]
    out = _arg("--out", ".blueprint-judge-jev" if jev else ".blueprint-judge") or ".blueprint-judge"
    llm_ref = None
    if _arg("--compare"):
        if not compare_target_ok(_arg("--compare"), out):
            raise SystemExit(f"--compare {_arg('--compare')} is the judge.json this run writes to {out}; pass a different --out")
        try:
            with open(_arg("--compare")) as f:
                llm_ref = json.load(f)
            if not isinstance(llm_ref, list):
                raise ValueError("expected a list of rows")
        except (OSError, ValueError) as exc:
            raise SystemExit(f"cannot read --compare file {_arg('--compare')}: {exc}")
    db = await mongo.connect(settings)
    query: dict = {"status": "completed", "blueprint": {"$ne": None}}
    query["trigger"] = {"$ne": "bench"} if "--sessions" in sys.argv else "bench"
    if _arg("--since"):
        query["created_at"] = {"$gte": _arg("--since")}
    runs = await db["blueprint_runs"].find(query).sort("created_at", -1).to_list(int(_arg("--limit", "40") or 40))
    if not runs:
        raise SystemExit("no completed runs match")
    # The judge thinks harder than the prep stages do, and gets room for three walkthroughs.
    llms = [] if jev else [OpenRouterChat(api_key=settings.openrouter_api_key, base_url=settings.openrouter_base_url, model=m, reasoning="medium",
                                          timeout_s=JUDGE_TIMEOUT_S, routing=EVAL_ROUTING, temperature=None) for m in models]
    sem = asyncio.Semaphore(int(_arg("--concurrency", "4") or 4))

    async def one(run):
        async with sem:
            row = await (judge_jev(client, run) if jev else judge(llms, run))
            print(f"{row.get('overall', 'ERR')} {row['company']} {row['level']} {row['round_type']} {row.get('verdict', row.get('error', ''))[:120]}",
                  flush=True)
            return row

    rows = await asyncio.gather(*(one(r) for r in runs))
    for llm in llms:
        await llm.aclose()
    if jev:
        await close_shared_decisions_client()
    report(rows, out, " (Jev quick screen)" if jev else "")
    if llm_ref is not None:
        res = compare(list(rows), llm_ref)
        if not res["n"]:
            print(f"compare vs {_arg('--compare')}: no overlapping runs")
        else:
            print(f"compare vs {_arg('--compare')}: n={res['n']} overall MAE={res['overall_mae']:.2f}")
            print("| Dimension | MAE |\n| --- | --- |")
            for d, e in res["dimension_mae"].items():
                print(f"| {d} | {e:.2f} |")
    print(f"report at {os.path.abspath(os.path.join(out, 'judge.md'))}")


if __name__ == "__main__":
    asyncio.run(main())
