"""Cost per round (audit 2026-12-12, C1): the meter, the estimate from the price table, the record stored on the run, and the trace tool's COST
section. A cost record, never a score. Nothing here calls a provider."""
import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.interviewer import cost, trace
from app.interviewer.cost import CostMeter, Prices, cost_of_record, cost_record, derive_usage, estimate, voice_usage_of
from tests.interviewer.fakes import say
from tests.interviewer.test_run import make, speak

FIXTURES = Path(__file__).parent / "fixtures"
USAGE = {"prompt_tokens": 9000, "completion_tokens": 100, "cost": 0.001, "prompt_tokens_details": {"cached_tokens": 8000},
         "completion_tokens_details": {"reasoning_tokens": 40}}


class Clock:
    def __init__(self) -> None:
        self.t = 100.0

    def __call__(self) -> float:
        return self.t


def test_the_meter_sums_model_usage_per_role_and_keeps_warm_ups_apart():
    m = CostMeter()
    m.on_model_usage("talker", "call", USAGE)
    m.on_model_usage("talker", "call", USAGE)
    m.on_model_usage("director", "call", {"prompt_tokens": 12000, "completion_tokens": 700, "cost": 0.002})
    m.on_model_usage("checks", "call", {"prompt_tokens": 500, "completion_tokens": 10, "cost": 0.0001})
    m.on_model_usage("director", "warm_up", {"prompt_tokens": 12000, "completion_tokens": 1, "cost": 0.0005})
    models = m.usage()["models"]
    assert models["talker"]["calls"] == 2 and models["talker"]["prompt_tokens"] == 18000 and models["talker"]["cached_tokens"] == 16000
    assert models["talker"]["reasoning_tokens"] == 80 and models["talker"]["cost_usd"] == pytest.approx(0.002)
    assert models["director"]["calls"] == 1 and models["checks"]["calls"] == 1
    assert models["warm_up"]["calls"] == 1 and models["warm_up"]["cost_usd"] == pytest.approx(0.0005)      # not booked on the director


def test_a_stream_closed_before_its_end_is_estimated_from_the_last_prompt_size_of_its_role_or_from_its_characters():
    m = CostMeter()
    m.on_model_usage("fallback", "unfinished", {"prompt_chars": 40_000})            # nothing seen for this role yet: characters / 4
    assert m.usage()["models"]["fallback"]["unfinished_prompt_tokens"] == 10_000
    m.on_model_usage("talker", "call", USAGE)
    m.on_model_usage("talker", "unfinished", {"prompt_chars": 1})                    # the role's last real prompt size wins
    t = m.usage()["models"]["talker"]
    assert t["unfinished"] == 1 and t["unfinished_prompt_tokens"] == 9000 and t["calls"] == 1
    est = estimate(m.usage(), Prices())
    assert est["unfinished_streams_usd_upper"] == pytest.approx((10_000 + 9_000) * 0.3 / 1_000_000)      # at the routing price cap, shown apart
    assert est["by_role_usd"]["talker"] == pytest.approx(0.001)


def test_a_call_without_a_reported_cost_is_priced_from_its_tokens_at_the_cap():
    m = CostMeter()
    m.on_model_usage("talker", "call", {"prompt_tokens": 1_000_000, "completion_tokens": 500_000})
    t = m.usage()["models"]["talker"]
    assert t["unpriced_calls"] == 1 and t["cost_usd"] == 0
    assert estimate(m.usage(), Prices())["by_role_usd"]["talker"] == pytest.approx(0.3 + 0.6)


def test_voice_usage_is_cumulative_per_process_and_room_time_counts_from_the_connect():
    clock = Clock()
    m = CostMeter(stt_provider="sarvam", tts_provider="sarvam", clock=clock)
    assert m.usage()["agent_seconds"] == 0                                             # not connected yet
    m.connected()
    clock.t += 600
    m.connected()                                                                      # a second call does not restart the clock
    m.on_voice_usage({"stt_seconds": 300.0, "tts_characters": 2000, "tts_audio_seconds": 120.0})
    m.on_voice_usage({"stt_seconds": 200.0, "tts_characters": 1500})                   # an older reading never lowers the total
    m.add_speech(42.0)
    m.on_cached_line("Give me a second.")
    u = m.usage()
    assert u["stt_seconds"] == 300.0 and u["tts_characters"] == 2000 and u["agent_seconds"] == 600.0
    assert u["speech_seconds"] == 42.0 and u["voice_cache"] == {"hits": 1, "characters": 17}


def test_the_estimate_prices_each_line_from_the_table_in_dollars_and_rupees():
    usage = {"models": {}, "stt_provider": "sarvam", "tts_provider": "sarvam", "stt_seconds": 600, "tts_characters": 10_000, "agent_seconds": 600}
    est = estimate(usage, Prices())
    assert est["stt_usd"] == pytest.approx(10 * 0.49 / 92, abs=1e-6)                  # Rs 0.49 a minute
    assert est["tts_usd"] == pytest.approx(20 / 92, abs=1e-6)                         # Rs 20 per 10k characters
    assert est["agent_usd"] == pytest.approx(0.10)                                     # $0.01 a minute
    assert est["total_inr"] == pytest.approx(4.9 + 20 + 9.2, abs=0.02) and est["inr_per_agent_minute"] == pytest.approx(3.41, abs=0.01)
    deepgram = estimate({**usage, "stt_provider": "deepgram", "tts_provider": "deepgram"}, Prices())
    assert deepgram["stt_usd"] == pytest.approx(10 * 0.0048) and deepgram["tts_usd"] == pytest.approx(10 * 0.030)


def test_the_price_table_comes_from_settings_and_a_missing_setting_keeps_the_list_price():
    prices = Prices.from_settings(SimpleNamespace(cost_sarvam_stt_inr_per_minute=0.30, cost_inr_per_usd=85.0))
    assert prices.sarvam_stt_inr_per_minute == 0.30 and prices.inr_per_usd == 85.0
    assert prices.livekit_agent_usd_per_minute == 0.01 and prices.deepgram_tts_usd_per_1k_chars == 0.030


def test_the_settings_carry_the_list_prices_read_on_2026_12_12(monkeypatch):
    from app.config import Settings
    for key, value in (("EXA_API_KEY", "x"), ("MONGODB_URL", "mongodb://x"), ("INTERNAL_API_KEY", "x")):
        monkeypatch.setenv(key, value)
    assert Prices.from_settings(Settings(_env_file=None)) == Prices()
    assert cost.PRICES_AS_OF == "2026-12-12"


def test_the_stored_record_names_its_prices_and_holds_no_score():
    m = CostMeter(stt_provider="sarvam", tts_provider="sarvam")
    m.on_model_usage("talker", "call", USAGE)
    record = m.record(Prices())
    assert record["version"] == cost.COST_VERSION and record["prices"]["as_of"] == "2026-12-12" and "list prices" in record["prices"]["kind"]
    assert set(record) == {"version", "usage", "estimate", "prices"}
    assert not any(word in json.dumps(record) for word in ("score", "rating", "rank", "grade", "verdict"))      # invariant 25: a cost record, not a score
    json.dumps(record)                                                                                            # plain JSON, storable as it is


def test_a_restarted_worker_carries_on_from_the_checkpointed_totals():
    first = CostMeter(stt_provider="sarvam", tts_provider="sarvam", clock=(c1 := Clock()))
    first.connected()
    c1.t += 120
    first.on_model_usage("talker", "call", USAGE)
    first.on_voice_usage({"stt_seconds": 110.0, "tts_characters": 500})
    first.add_speech(30)
    saved = first.record(Prices())

    second = CostMeter(clock=(c2 := Clock()))
    second.restore(saved)
    second.connected()
    c2.t += 60
    second.on_model_usage("talker", "call", USAGE)
    second.on_voice_usage({"stt_seconds": 50.0, "tts_characters": 200})                 # the new process's own session starts from zero
    u = second.usage()
    assert u["models"]["talker"]["calls"] == 2 and u["stt_seconds"] == 160.0 and u["tts_characters"] == 700
    assert u["agent_seconds"] == 180.0 and u["speech_seconds"] == 30.0 and u["stt_provider"] == "sarvam"


@pytest.mark.parametrize("bad", [None, "x", 5, {"usage": "x"}, {"models": {"talker": "x"}, "stt_seconds": "many"}])
def test_the_meter_never_raises_on_bad_input(bad):
    m = CostMeter()
    m.restore(bad)
    m.on_model_usage("talker", "call", bad)
    m.on_model_usage("talker", "unfinished", bad)
    m.on_voice_usage(bad)
    m.add_speech(-1)
    assert isinstance(m.record(), dict)


def test_voice_usage_reads_the_librarys_summary_and_ignores_what_it_does_not_know():
    usage = SimpleNamespace(model_usage=[
        SimpleNamespace(type="stt_usage", audio_duration=61.5),
        SimpleNamespace(type="tts_usage", characters_count=1200, audio_duration=70.0),
        SimpleNamespace(type="tts_usage", characters_count=300, audio_duration=10.0),
        SimpleNamespace(type="llm_usage", input_tokens=5),
    ])
    assert voice_usage_of(usage) == {"stt_seconds": 61.5, "tts_characters": 1500, "tts_audio_seconds": 80.0}
    assert voice_usage_of(None) == voice_usage_of(object()) == {"stt_seconds": 0.0, "tts_characters": 0, "tts_audio_seconds": 0.0}


def test_a_record_without_a_cost_block_is_derived_from_its_turns_and_briefs_and_says_so():
    record = {"turns": [
        {"speaker": "interviewer", "at": 10.0, "text": "Hello there.", "usage": {"prompt_tokens": 100, "completion_tokens": 5, "cost": 0.0001}},
        {"speaker": "candidate", "at": 40.0, "text": "Hi."},
        {"speaker": "interviewer", "at": 70.0, "text": "Never played.", "spoken": False},
        {"speaker": "interviewer", "at": 130.0, "text": "Bye."}],
        "briefs": [{"usage": {"prompt_tokens": 9000, "completion_tokens": 700, "cost": 0.0015}}, {"brief": {}}]}
    usage = derive_usage(record)
    assert usage["tts_characters"] == len("Hello there.") + len("Bye.")                # a turn the voice never played costs no characters
    assert usage["agent_seconds"] == 120.0 and usage["stt_seconds"] == 120.0           # the span of the turns: an upper bound
    assert usage["models"]["talker"]["calls"] == 1 and usage["models"]["director"]["calls"] == 1
    priced = cost_of_record(record, Prices())
    assert "derived" in priced and priced["estimate"]["models_usd"] == pytest.approx(0.0016)
    stored = cost_record({**usage, "agent_seconds": 600}, Prices())
    assert "derived" not in cost_of_record({"cost": stored, "turns": []}, Prices())     # a stored block is re-priced, never derived
    cheaper = cost_of_record({"cost": stored}, Prices(livekit_agent_usd_per_minute=0.0))
    assert cheaper["estimate"]["agent_usd"] == 0 and stored["estimate"]["agent_usd"] == pytest.approx(0.10)


def test_the_text_lines_name_every_part_and_survive_a_partial_block():
    m = CostMeter(stt_provider="sarvam", tts_provider="deepgram")
    m.on_model_usage("talker", "call", USAGE)
    m.on_model_usage("fallback", "unfinished", {"prompt_chars": 4000})
    m.on_cached_line("Okay.")
    text = "\n".join(cost.lines(m.record(Prices())))
    for part in ("total: $", "Rs ", "model talker: 1 calls", "88 % cached", "model fallback", "closed early", "upper bound",
                 "speech-to-text (sarvam)", "voice (deepgram)", "played from the cache", "agent room time"):
        assert part in text
    assert cost.lines({})[0].startswith("cost per round")


# ---------------------------------------------------------------- the run stores it

def test_the_checkpoint_and_the_end_of_the_round_both_carry_the_cost_so_a_crash_keeps_it():
    async def go():
        meter = CostMeter(stt_provider="sarvam", tts_provider="sarvam")
        run, deps, _ = make([say("Hi, I'm Siddharth.")], cost=meter, prices=Prices(inr_per_usd=100.0))
        run.speaker.voice_usage = lambda: {"stt_seconds": 12.0, "tts_characters": 18, "tts_audio_seconds": 1.5}
        meter.on_model_usage("talker", "call", USAGE)
        await run.start(None)
        await speak(run)
        await run.checkpoint_now()
        checkpointed = json.loads(json.dumps(deps.store.runs["s1"]["cost"]))
        await run.finish("ended_by_interviewer")
        return checkpointed, deps.store.runs["s1"]

    checkpointed, final = asyncio.run(go())
    assert checkpointed["usage"]["models"]["talker"]["calls"] == 1 and checkpointed["usage"]["tts_characters"] == 18
    assert final["ended_at"] and final["cost"]["usage"]["stt_seconds"] == 12.0
    assert final["cost"]["prices"]["inr_per_usd"] == 100.0 and final["cost"]["estimate"]["total_usd"] > 0
    assert "cost" not in (final.get("live_summary") or {})                                # the API's summary (an evaluation input) carries no cost


def test_a_run_resumed_from_a_checkpoint_restores_the_meter_and_a_broken_meter_never_blocks_the_end():
    async def go():
        run, deps, _ = make([say("Welcome back.")])
        earlier = CostMeter(stt_provider="sarvam", tts_provider="sarvam")
        earlier.on_model_usage("director", "call", USAGE)
        run.conductor.start()
        await run.start({"session_id": "s1", "seq": 0, "history": [], "summary": "", "mirror": {}, "checkpoint": run.conductor.checkpoint(),
                         "cost": earlier.record()})
        restored = run.cost.usage()["models"]["director"]["calls"]

        class Broken:
            def on_voice_usage(self, usage):
                raise RuntimeError("meter down")

            def record(self, prices=None):
                raise RuntimeError("meter down")
        run.cost = Broken()
        run.on_voice_usage(object())
        await run.finish("ended_by_interviewer")
        return restored, deps

    restored, deps = asyncio.run(go())
    assert restored == 1
    assert deps.store.runs["s1"]["ended_at"] and "cost" not in deps.store.runs["s1"]      # the end is recorded with no cost block
    assert deps.api.ended and deps.api.ended[0][1] == "ended_by_interviewer"


# ---------------------------------------------------------------- the trace tool shows it

def test_the_trace_tool_prints_a_cost_section_on_request_and_findings_only_output_is_unchanged(capsys):
    path = str(FIXTURES / "live_03bc5a6f.json")
    trace.main(["--file", path, "--findings-only"])
    plain = capsys.readouterr().out
    assert "COST" not in plain and plain.lstrip().startswith("FINDINGS: 11 fail, 5 other (16 in all)")
    trace.main(["--file", path, "--findings-only", "--cost"])
    with_cost = capsys.readouterr().out
    assert with_cost.index("COST") < with_cost.index("FINDINGS") and "derived: from stored turns and briefs" in with_cost
    assert "agent room time: 12.8 min" in with_cost and plain.strip() in with_cost      # the findings themselves are byte-for-byte the same


def test_a_stored_cost_block_reaches_the_trace_record_from_the_run_or_its_checkpoint_and_shows_with_the_whole_round(capsys):
    block = CostMeter(stt_provider="sarvam", tts_provider="sarvam").record()
    assert trace.session_record({"session_id": "s", "cost": block}, [], [])["cost"] == block
    assert trace.session_record({"session_id": "s", "checkpoint": {"cost": block}}, [], [])["cost"] == block      # a crashed round: the checkpoint's
    assert "cost" not in trace.session_record({"session_id": "s"}, [], [])
    trace.report({"session_id": "s", "turns": [], "briefs": [], "cost": block})
    assert "COST" in capsys.readouterr().out
    assert trace.cost_section({"turns": "nonsense", "cost": {"usage": 5}})[1].startswith("COST")                 # never raises
