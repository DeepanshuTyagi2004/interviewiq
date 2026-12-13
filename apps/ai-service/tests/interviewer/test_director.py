import asyncio

from app.interviewer.director import Director
from app.interviewer.llm import LLMUnavailable
from tests.interviewer.fakes import FakeChat


def test_merges_triggers_into_single_flight_runs_and_survives_failures():
    briefs, failures, built = [], [], []

    async def build():
        built.append(1)
        await asyncio.sleep(0)
        return [{"role": "user", "content": "x"}]

    async def on_brief(brief, meta):
        briefs.append((brief.for_position, meta["triggers"]))

    async def on_failure(error):
        failures.append(error)

    async def run():
        chat = FakeChat(briefs=[{"for_position": 3, "goal": "probe"}, LLMUnavailable("down"), {"goal": "missing position"}])
        d = Director(chat, build, on_brief, on_failure)
        d.trigger({"turns"})
        d.trigger({"time"})        # issued before the loop first runs: both merge into the first run
        await d.idle()
        d.trigger({"item"})
        await asyncio.sleep(0)     # the run has started (it is building its messages) ...
        d.trigger({"proctor"})     # ... so this one arrives mid-flight and merges into the NEXT run
        await d.idle()
        return d

    d = asyncio.run(run())
    assert briefs == [(3, ["time", "turns"])]
    assert len(failures) == 2 and d.runs == 1      # the "item" run fails (LLMUnavailable); "proctor" gets an invalid brief
    assert len(built) == 3


def test_the_brief_carries_the_directors_read_of_how_the_current_problem_is_going():
    from app.interviewer.brief import BRIEF_SCHEMA, Brief

    assert Brief.model_validate({"for_position": 1, "problem_signal": "struggling"}).problem_signal == "struggling"
    assert Brief.model_validate({"for_position": 1}).problem_signal == "unknown"
    assert BRIEF_SCHEMA["properties"]["problem_signal"]["enum"] == ["strong", "adequate", "struggling", "unknown"]


def test_workspace_triggers_are_coalesced_into_one_run_per_gap_and_urgent_ones_skip_the_gap():
    """03bc5a6f: ~55 runs in 13 min, 4-6 s apart. A gap function is injected (real seconds, tiny here); the run passes `default_gap`."""
    from app.interviewer.director import MIN_GAP_S, WORKSPACE_GAP_S, default_gap
    assert default_gap({"workspace"}) == WORKSPACE_GAP_S and default_gap({"turns", "workspace"}) == MIN_GAP_S
    assert default_gap({"item"}) == 0.0 and default_gap({"workspace", "stale"}) == 0.0 and default_gap({"time"}) == 0.0
    started = []

    async def build():
        started.append(1)
        return [{"role": "user", "content": "x"}]

    async def on_brief(brief, meta):
        pass

    async def run():
        chat = FakeChat(briefs=[{"for_position": 1}] * 6)
        d = Director(chat, build, on_brief, gap_for=lambda r: 0.0 if "item" in r else 0.3, stamp=lambda: 7)
        d.trigger({"workspace"})
        await d.idle()
        assert len(started) == 1
        for _ in range(5):                       # keystrokes inside the gap: merged into ONE later run, never five
            d.trigger({"workspace"})
            await asyncio.sleep(0.01)
        assert len(started) == 1
        await d.idle()
        assert len(started) == 2
        d.trigger({"item"})                      # a real state change does not wait
        await d.idle()
        return d

    d = asyncio.run(run())
    assert d.runs == 3 and len(started) == 3


def test_the_brief_meta_carries_the_stamp_of_when_its_request_was_built():
    """(audit section 3, 2026-12-12) The stamp was taken when the run was asked for; the pacing can hold a run, and the request then holds every turn
    spoken meanwhile, so a brief that had seen everything was dated late and dropped. Turns spoken while the model writes still age it."""
    got = []
    n = {"turns": 4}

    class SlowChat(FakeChat):
        async def json(self, messages, *a, **k):
            n["turns"] = 9                       # they speak while the model writes: the brief has NOT seen these
            return await super().json(messages, *a, **k)

    async def build():
        return [{"role": "user", "content": "x"}]

    async def on_brief(brief, meta):
        got.append(meta["stamp"])

    async def run():
        d = Director(SlowChat(briefs=[{"for_position": 1}]), build, on_brief, stamp=lambda: n["turns"])
        d.trigger({"turns"})
        n["turns"] = 6                           # they speak after the run was asked for and before its request is built: the brief HAS seen these
        await d.idle()

    asyncio.run(run())
    assert got == [6]


def test_a_run_held_by_the_pacing_is_stamped_when_it_starts_and_each_run_gets_its_own_stamp():
    got = []
    n = {"turns": 1}

    async def build():
        return [{"role": "user", "content": "x"}]

    async def on_brief(brief, meta):
        got.append(meta["stamp"])

    async def run():
        d = Director(FakeChat(briefs=[{"for_position": 1}] * 2), build, on_brief, gap_for=lambda r: 0.05, stamp=lambda: n["turns"])
        d.trigger({"turns"})
        await d.idle()
        d.trigger({"turns"})                     # asked at once, held by the gap
        await asyncio.sleep(0.01)
        n["turns"] = 5                           # spoken while it waits: in the request when it is built
        await d.idle()

    asyncio.run(run())
    assert got == [1, 5]


def test_the_brief_carries_the_candidates_current_approach():
    from app.interviewer.brief import BRIEF_SCHEMA, Brief
    b = Brief.model_validate({"for_position": 2, "approach": "two pointers over the array appended to itself", "approach_viable": "yes"})
    assert b.approach_viable == "yes" and "two pointers" in b.approach
    assert Brief.model_validate({"for_position": 2}).approach_viable == "unknown"
    assert BRIEF_SCHEMA["properties"]["approach_viable"]["enum"] == ["yes", "no", "unknown"]


def test_the_talker_is_told_to_follow_a_viable_approach_and_a_slow_brief_is_dated():
    from app.interviewer.prompts import state_block
    item = {"item_id": "problem-1", "kind": "slot", "phase": "core", "elapsed_min": 3, "max_min": 15, "hint_step": 0}
    brief = {"goal": "probe", "next_move": {"action": "probe", "detail": "ask about complexity"}, "approach": "two pointers on the doubled array",
             "approach_viable": "yes"}
    base = {"round_elapsed_min": 4, "round_min": 30, "item": item, "goals": [], "free_min": 5, "brief": brief, "brief_age": 2}
    text = state_block(base)
    assert "Their current approach: two pointers on the doubled array" in text and "follow THEIR approach" in text and "written before their last turn" in text
    dead = state_block({**base, "brief": {**brief, "approach_viable": "no"}})
    assert "dead end" in dead and "follow THEIR approach" not in dead


# ---------------------------------------------------------------- 2026-12-10: back-off, retry, callbacks, fewer runs

class _Time:
    """A fake clock whose sleep advances it: pacing tests never sleep for real."""

    def __init__(self):
        self.t, self.slept = 1000.0, 0.0

    def now(self):
        return self.t

    async def sleep(self, s):
        self.t += s
        self.slept += s
        await asyncio.sleep(0)


def _director(chat, tm, on_brief=None, **kw):
    async def build():
        return [{"role": "user", "content": "x"}]

    async def ok(brief, meta):
        pass
    return Director(chat, build, on_brief or ok, clock=tm.now, sleep=tm.sleep, **kw)


def test_a_failed_urgent_run_is_asked_again_once_and_a_turns_run_is_not():
    from app.interviewer.llm import LLMUnavailable
    tm = _Time()

    async def go(reason):
        chat = FakeChat(briefs=[LLMUnavailable("blip"), LLMUnavailable("blip"), {"for_position": 1}])
        d = _director(chat, tm)
        d.trigger({reason})
        await d.idle()
        return d, chat
    d, chat = asyncio.run(go("item"))
    assert len(chat.calls) == 2 and d.failures == 2 and d.runs == 0            # once more, then given up (retried once)
    d, chat = asyncio.run(go("turns"))
    assert len(chat.calls) == 1 and d.failures == 1


def test_after_two_failures_the_director_waits_before_the_next_run_and_a_billing_error_waits_the_cap():
    from app.interviewer.director import BACKOFF_AFTER, BACKOFF_BASE_S, BACKOFF_CAP_S
    from app.interviewer.llm import LLMBillingError, LLMUnavailable
    tm = _Time()

    async def go(first):
        chat = FakeChat(briefs=[*first, {"for_position": 1}])
        d = _director(chat, tm, gap_for=lambda r: 0.0)
        for _ in range(len(first)):
            d.trigger({"turns"})
            await d.idle()
        before = tm.slept
        d.trigger({"turns"})
        await d.idle()
        return tm.slept - before, d
    waited, d = asyncio.run(go([LLMUnavailable("a")] * BACKOFF_AFTER))
    assert waited >= BACKOFF_BASE_S and d.runs == 1
    waited, d = asyncio.run(go([LLMBillingError("402")]))
    assert waited >= BACKOFF_CAP_S


def test_a_callback_that_raises_does_not_kill_the_loop():
    tm, seen = _Time(), []

    async def on_brief(brief, meta):
        seen.append(brief.for_position)
        raise RuntimeError("boom")

    async def go():
        d = _director(FakeChat(briefs=[{"for_position": 1}, {"for_position": 2}]), tm, on_brief=on_brief)
        d.trigger({"turns"})
        await d.idle()
        d.trigger({"turns"})
        await d.idle()
    asyncio.run(go())
    assert seen == [1, 2]


def test_a_workspace_only_wake_with_nothing_worth_reading_is_dropped_at_the_staleness_limit_and_never_run():
    """Audit 2026-12-12 (C2): keystrokes alone never buy a run. The staleness limit used to run it after 60 s; now it is dropped there."""
    from app.interviewer.director import STALE_RUN_S
    tm, worth = _Time(), {"yes": False}

    async def go():
        chat = FakeChat(briefs=[{"for_position": 1}] * 4)
        d = _director(chat, tm, gap_for=lambda r: 0.0 if "item" in r else 12.0, worth_running=lambda r: worth["yes"])
        d.trigger({"workspace"})                         # the first run is never filtered
        await d.idle()
        t0 = tm.t
        d.trigger({"workspace"})
        await d.idle()                                   # nothing worth reading: it waits out the staleness limit, then is dropped
        stale_wait, runs_after_drop = tm.t - t0, d.runs
        worth["yes"] = True
        t1 = tm.t
        d.trigger({"workspace"})
        await d.idle()                                   # worth reading: only the gap
        gap_wait = tm.t - t1
        worth["yes"] = False
        t2 = tm.t
        d.trigger({"item"})
        await d.idle()                                   # urgent: never filtered
        return d, stale_wait, runs_after_drop, gap_wait, tm.t - t2
    d, stale_wait, runs_after_drop, gap_wait, urgent_wait = asyncio.run(go())
    assert runs_after_drop == 1 and d.dropped_wakes == 1 and stale_wait >= STALE_RUN_S - 1
    assert d.runs == 3 and gap_wait <= 13 and urgent_wait == 0


def test_a_candidate_turn_with_nothing_worth_reading_still_runs_at_the_staleness_limit():
    from app.interviewer.director import STALE_RUN_S
    tm = _Time()

    async def go():
        d = _director(FakeChat(briefs=[{"for_position": 1}] * 3), tm, gap_for=lambda r: 12.0, worth_running=lambda r: False)
        d.trigger({"turns"})
        await d.idle()
        t0 = tm.t
        d.trigger({"turns", "workspace"})                # a turn is among the reasons: the limit still runs it
        await d.idle()
        return d, tm.t - t0
    d, waited = asyncio.run(go())
    assert d.runs == 2 and d.dropped_wakes == 0 and waited >= STALE_RUN_S - 1


def test_a_reason_that_arrives_while_a_keystroke_wake_waits_is_not_lost_with_it():
    tm, worth = _Time(), {"yes": False}

    async def go():
        d = _director(FakeChat(briefs=[{"for_position": 1}] * 3), tm, gap_for=lambda r: 0.0 if "item" in r else 12.0, worth_running=lambda r: worth["yes"])
        d.trigger({"workspace"})
        await d.idle()
        d.trigger({"workspace"})
        await asyncio.sleep(0)                           # the loop is pacing the keystroke wake
        d.trigger({"item"})                              # a real change of state merges in: urgent, so it runs at once
        await d.idle()
        return d
    d = asyncio.run(go())
    assert d.runs == 2 and d.dropped_wakes == 0


def test_the_brief_is_asked_with_the_configured_output_cap():
    from app.interviewer.director import DEFAULT_MAX_TOKENS
    seen = []

    class Capped(FakeChat):
        async def json(self, messages, schema_name, schema, max_tokens=3000):
            seen.append(max_tokens)
            return await super().json(messages, schema_name, schema, max_tokens)

    async def go():
        async def nothing(brief, meta):
            return None

        async def messages():
            return []
        for cap in (None, 1234):
            d = Director(Capped(briefs=[{"for_position": 1}]), messages, nothing, max_tokens=cap)
            d.trigger({"turns"})
            await d.idle()
    asyncio.run(go())
    assert seen == [DEFAULT_MAX_TOKENS, 1234]


def test_turn_carries_content_on_twelve_ordinary_turns():
    from app.interviewer.director import turn_carries_content as c
    cases = [("Hmm", None, False), ("uh", None, False), ("Okay", None, False), ("Okay, got it, thanks", None, False),
             ("I would use a hash map to store the seen values", None, True), ("binary search", None, True), ("What is the input size?", None, True),
             ("Can you repeat that?", None, True), ("so we need the longest substring without repeating characters", "reading_problem", False),
             ("let me think about the edge cases here", "thinking_aloud", False), ("the complexity is O of n log n", "to_interviewer", True),
             ("Right, so first I sort the array", None, True)]
    got = [(t, c(t, p)) for t, p, _ in cases]
    assert got == [(t, want) for t, _, want in cases], got


def test_code_changed_meaningfully_on_ordinary_edits():
    from app.interviewer.director import code_changed_meaningfully as ch
    base = "def f(xs):\n    seen = set()\n    for x in xs:\n        seen.add(x)\n    return seen\n"
    assert not ch(base, base)
    assert not ch(base, base.replace("seen", "s", 1))                     # one renamed line
    assert not ch(base, base + "\n")
    assert ch(base, base + "def g():\n    return 1\n    # new\n")           # three new lines
    assert ch("", "x = 1\ny = 2\nz = 3\n")
    assert ch(base, base + "#" * 130)                                      # a long single line
    assert ch(base, "")                                                    # code deleted
