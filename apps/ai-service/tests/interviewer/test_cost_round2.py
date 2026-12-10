"""Run-level checks for the 2026-12-10 cost round: the talker's history trims in blocks, the director's transcript window, the early addressed check,
the tool-menu hash and the director warm-up. Nothing here sleeps for real."""
import asyncio

from app.interviewer.run import HISTORY_DROP, HISTORY_TRIM_AT, InterviewRun
from tests.interviewer.fakes import FakeChat
from tests.interviewer.test_run import make


def test_the_talker_history_trims_in_blocks_so_the_prefix_holds_between_trims():
    run = object.__new__(InterviewRun)
    run.history = []
    prefixes, trims = [], 0
    for i in range(80):
        run.history.append({"role": "user" if i % 2 == 0 else "assistant", "content": f"m{i}"})
        before = list(run.history)
        sent = list(run._talker_history())
        if len(sent) < len(before):
            trims += 1
            assert len(before) - len(sent) == HISTORY_DROP and len(before) == HISTORY_TRIM_AT + 1
        else:
            assert sent[: len(prefixes[-1])] == prefixes[-1] if prefixes else True
        prefixes.append(sent) if len(sent) == len(before) else prefixes.clear()
    assert trims >= 3 and len(run.history) <= HISTORY_TRIM_AT


def test_the_directors_transcript_window_is_stable_between_trims():
    run = object.__new__(InterviewRun)
    run.transcript, run._director_tx_start = [], 0
    starts = set()
    for i in range(300):
        run.transcript.append({"seq": i, "speaker": "candidate", "text": "x"})
        starts.add(run._director_transcript()[0]["seq"])
    assert len(starts) <= 6 and run._director_transcript()[-1]["seq"] == 299      # a handful of trims over 300 turns, not 180


def test_the_tools_hash_names_the_menu_and_changes_with_it():
    run, _, _ = make([])
    h = run._tools_hash()
    assert h is None or len(h) == 8
    run.talker._tools_now = lambda: [{"function": {"name": "a"}}]
    h1 = run._tools_hash()
    run.talker._tools_now = lambda: [{"function": {"name": "a"}}, {"function": {"name": "b"}}]
    assert h1 != run._tools_hash()


def test_director_warm_up_sends_exactly_the_stable_prefix_with_the_schema():
    from app.interviewer.prompts import director_prefix_messages

    class Warm(FakeChat):
        async def warm_up(self, messages, tools=None, schema_name=None, schema=None):
            self.calls.append((messages, schema_name, schema is not None))
            return True
    run, deps, _ = make([])
    deps.director_chat = Warm()
    assert asyncio.run(run.warm_director()) is True
    messages, name, has_schema = deps.director_chat.calls[0]
    assert messages == director_prefix_messages(deps.blueprint, deps.context) and name == "brief" and has_schema


def test_a_final_segment_starts_the_model_check_early_and_the_turn_reuses_it():
    async def go():
        run, deps, _ = make([])
        run.d.addressed_mode = "on"
        deps.talker_chat.briefs = [{"addressed": "to_interviewer", "confidence": 0.95}] * 3
        run.begun.set()
        run.on_user_transcript("so maybe we could try something like a sliding window over it", True, 0.0)
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        started = len(deps.talker_chat.calls)
        early = run._early_addr
        run.on_user_text("so maybe we could try something like a sliding window over it")
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        return started, len(deps.talker_chat.calls), early, run._addr_ctx
    started, after, early, ctx = asyncio.run(go())
    assert started == 1 and early is not None            # the check ran before the turn ended
    assert after == 1 and ctx.get("early") is True       # and the end of the turn did not ask again


def test_a_changed_transcript_runs_the_check_again():
    async def go():
        run, deps, _ = make([])
        run.d.addressed_mode = "on"
        deps.talker_chat.briefs = [{"addressed": "thinking_aloud", "confidence": 0.95}] * 3
        run.begun.set()
        run.on_user_transcript("so maybe we could try something like a sliding window", True, 0.0)
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        run.on_user_text("so maybe we could try something different with two pointers instead")
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        return len(deps.talker_chat.calls)
    assert asyncio.run(go()) == 2
