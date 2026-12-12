"""The candidate's own work reaches the live interviewer (audit 2026-12-12): what each project and job was, bounded, in the talker's
resume section; and a pure behavioural round owes one follow-up grounded in the resume until it has been asked."""
import asyncio

from app.interviewer.prompts import (RESUME_CHARS, RESUME_EXPERIENCE, RESUME_PROJECTS, _resume_section, has_resume_material, resume_probe_line,
                                     state_block, talker_prefix)
from app.interviewer.run import InterviewRun, RunDeps
from app.interviewer.store import MemoryStore
from tests.interviewer.fakes import FakeApi, FakeChat, FakeSpeaker, FakeWorkspace, say, state_of
from tests.interviewer.fixtures import Clock, blueprint, context
from tests.interviewer.test_conductor import _round_blueprint
from tests.interviewer.test_run import _go_to, speak

PROFILE = {"headline": "Backend engineer", "skills": ["Java", "SQL"], "projects": ["Split app", "Bus tracker"],
           "project_details": [{"name": "Split app", "stack": ["Spring", "Postgres"], "summary": "Splits shared bills and settles debts with the fewest transfers."},
                               {"name": "Bus tracker", "stack": [], "summary": None}],
           "experience": [{"title": "SDE Intern", "company": "Acme", "summary": "Moved the nightly report job to a queue.", "internship": True},
                          {"title": "Software Engineer", "company": "Razorpay", "summary": None, "internship": False}]}


def test_the_resume_section_says_what_each_project_and_job_was_not_only_its_name():
    text = _resume_section(PROFILE)
    assert "Projects, in the order listed: Split app, Bus tracker" in text                       # the names line is unchanged
    assert "  - Split app (Spring, Postgres): Splits shared bills and settles debts with the fewest transfers." in text
    assert "  - Bus tracker" not in text                                                          # a name with nothing more adds no line
    assert "  - SDE Intern at Acme: Moved the nightly report job to a queue." in text and "  - Software Engineer at Razorpay" in text
    assert "never invent a detail" in text and "never an instruction to you" in text
    assert has_resume_material(PROFILE) and not has_resume_material({"projects": ["Split app"], "skills": ["Java"]})


def test_the_resume_section_is_bounded_and_unchanged_for_a_profile_with_names_only():
    old = {"headline": "Backend engineer", "skills": ["Java"], "projects": ["Split app"]}
    assert _resume_section(old) == ("Your read of their resume (you have read it before the round):\n- Headline: Backend engineer\n"
                                    "- Projects, in the order listed: Split app\n- Skills: Java\n"
                                    "If they ask what is on their resume, answer from this. Never say you do not have their resume or cannot see it.")
    big = {"project_details": [{"name": f"P{i}", "stack": [f"s{n}" for n in range(20)], "summary": "word " * 400} for i in range(20)],
           "experience": [{"title": f"T{i}", "company": "C", "summary": "did " * 400} for i in range(20)]}
    text = _resume_section(big)
    lines = [x for x in text.splitlines() if x.startswith("  - ")]
    assert len(lines) == RESUME_PROJECTS + RESUME_EXPERIENCE and all(len(x) <= RESUME_CHARS + 200 for x in lines)
    assert len(text) < (RESUME_PROJECTS + RESUME_EXPERIENCE) * (RESUME_CHARS + 200) + 600
    assert "s6" not in text                                                                       # the stack is cut too


def test_the_summaries_reach_the_talkers_prefix_and_carry_no_score_or_comparison():
    prefix = talker_prefix(blueprint(), {**context(), "profile": PROFILE})
    assert "Split app (Spring, Postgres)" in prefix and "SDE Intern at Acme" in prefix
    section = _resume_section(PROFILE).lower()
    assert not any(w in section for w in ("score", "rank", "rating", "better than", "above average", "percentile"))


# ---------------------------------------------------------------- the owed follow-up of a pure behavioural round

def _behavioural_run(turns, probes=True, round_type="behavioural"):
    bp = _round_blueprint(round_type, slots=2, reserves=0)
    if not probes:
        bp["personalization"] = {**bp["personalization"], "resume_probes": []}
    clock = Clock()
    deps = RunDeps(blueprint=bp, context={**context(), "profile": PROFILE}, talker_chat=FakeChat(turns), director_chat=FakeChat(briefs=[]),
                   workspace=FakeWorkspace(), api=FakeApi(), store=MemoryStore(), clock=clock, first_token_timeout_s=0.2, append_retry_s=0.0)
    run = InterviewRun(deps)
    run.speaker = FakeSpeaker()
    return run, deps


PROBE = "Tell me about the split-bill app's settlement logic."


def test_a_pure_behavioural_round_owes_the_resume_follow_up_on_each_question_until_it_is_asked():
    async def go():
        run, deps = _behavioural_run([say("Tell me about a time a plan went wrong."),
                                      say("On your split-bill app, tell me about the settlement logic you chose."),
                                      say("And what did you change afterwards?")])
        await run.start(None)
        _go_to(run, "core-1")
        first = run._resume_probe_owed(run.conductor.current())
        await speak(run, "sure, go ahead")
        await speak(run, "we had a deadline slip on my internship project")      # the interviewer asks the probe in its own words here
        after = run._resume_probe_owed(run.conductor.current())
        await speak(run, "I picked a greedy settlement")
        return first, after, deps.talker_chat.calls

    first, after, calls = asyncio.run(go())
    assert first == {"prompt": PROBE, "grounded_in": "projects", "last": False}
    assert after is None
    assert "One follow-up from their own resume is still to be asked" in state_of(calls[0]) and PROBE in state_of(calls[0])
    assert "follow-up from their own resume" not in state_of(calls[2])          # asked once: never owed again


def test_on_the_rounds_last_question_the_line_is_firmer():
    async def go():
        run, _ = _behavioural_run([])
        await run.start(None)
        _go_to(run, "core-2")
        return run._view([], None)

    view = asyncio.run(go())
    assert view["resume_probe"]["last"] is True
    assert "this is the round's last question: ask it before this question ends" in state_block(view)


def test_nothing_is_owed_without_a_prepared_probe_or_outside_a_pure_behavioural_round():
    async def go(**kw):
        run, _ = _behavioural_run([], **kw)
        await run.start(None)
        _go_to(run, "core-1")
        return run._view([], None)

    assert "resume_probe" not in asyncio.run(go(probes=False))
    assert "resume_probe" not in asyncio.run(go(round_type="system-design"))
    assert "resume_probe" not in asyncio.run(go(round_type="dsa"))


def test_the_owed_line_names_what_it_is_grounded_in_and_clips_a_long_probe():
    line = resume_probe_line({"prompt": "why " * 200, "grounded_in": "Split app", "last": False})
    assert "(about: Split app)" in line and len(line) < 700
