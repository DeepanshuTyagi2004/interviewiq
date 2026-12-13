"""The voice cache (audit 2026-12-12, C4; INTERVIEWER_VOICE_CACHE, default off): fixed wordings rendered once per voice and replayed from
disk. What these tests pin: only the fixed vocabulary is ever cached, the key separates voices and paces, and a miss, a bad file or a voice
error always falls back to normal synthesis. No voice is called: the synthesiser and the frames are fakes."""
import asyncio
from types import SimpleNamespace

from livekit.agents import Agent

from app.interviewer import fillers, worker
from app.interviewer.agent import InterviewerAgent, LiveKitSpeaker
from app.interviewer.cost import CostMeter
from app.interviewer.lines import LINES
from app.interviewer.run import BILLING_END_LINE, STT_DEAD_LINE
from app.interviewer.voice_cache import MAX_FAILURES, VoiceCache, cacheable_lines
from tests.interviewer.fixtures import blueprint

LINE = fillers.STAGES[0][0]                 # "Give me a second."
RATE = 24000


def _frame(data: bytes, rate: int, channels: int):
    return SimpleNamespace(data=data, sample_rate=rate, num_channels=channels)


class Synth:
    """Stands in for `tts.synthesize`: yields events with frames; counts what it was asked for."""

    def __init__(self, fail: bool = False, seconds: float = 0.25) -> None:
        self.asked: list[str] = []
        self.fail, self.seconds = fail, seconds

    def __call__(self, text: str):
        self.asked.append(text)
        return self._stream()

    async def _stream(self):
        if self.fail:
            raise RuntimeError("voice down")
        pcm = b"\x01\x00" * int(RATE * self.seconds)
        for i in range(0, len(pcm), 2000):
            yield SimpleNamespace(frame=_frame(memoryview(pcm[i:i + 2000]), RATE, 1))


def _cache(tmp_path, synth=None, identity=("sarvam", "bulbul:v4-flash", "shubh_enhi_ads", "default", RATE), meter=None, allowed=None):
    return VoiceCache(tmp_path, identity=identity, allowed=allowed or cacheable_lines(blueprint()), synthesize=synth or Synth(),
                      meter=meter, make_frame=_frame)


def test_only_the_fixed_vocabulary_is_listed_and_nothing_else_can_be_cached():
    bp = {**blueprint(), "realism": {"habits": {"acks": ["Got it.", "Makes sense."], "backchannels": ["Mm.", "Right."],
                                                "fillers": {"stage0": ["One sec.", "Bear with me a moment."]}}}}
    listed = cacheable_lines(bp, extra=("I'm sorry, I have to stop here.",))
    for wording in (LINE, LINES["backchannel"][0], LINES["addressed:checkin"][0], fillers.RECOVERY_APOLOGY[0], "Got it.", "Mm.", "One sec.",
                    "I'm sorry, I have to stop here."):
        assert wording in listed
    assert all("{" not in w and len(w) <= 200 for w in listed)
    assert "Tell me about your project at Flipkart." not in listed
    assert cacheable_lines(None) and cacheable_lines({"realism": "odd"})          # an odd blueprint never raises


def test_a_miss_returns_nothing_and_the_line_is_rendered_once_in_the_background_then_played_from_the_cache(tmp_path):
    async def go():
        meter, synth = CostMeter(), Synth()
        cache = _cache(tmp_path, synth, meter=meter)
        assert cache.get(LINE) is None and meter.voice_cache["hits"] == 0     # a miss: the caller synthesises the line as always
        cache.want(LINE)
        cache.want(LINE)                                                       # asked twice while rendering: one rendering
        await asyncio.gather(*cache._rendering.values())
        frames = cache.get(LINE)
        cache.want(LINE)                                                       # already cached: nothing more
        return synth, meter, frames, cache

    synth, meter, frames, cache = asyncio.run(go())
    assert synth.asked == [LINE]
    assert frames and b"".join(f.data for f in frames) == b"\x01\x00" * 6000 and all(f.sample_rate == RATE for f in frames)
    assert len(frames) == 3                                                    # 0.25 s in 100 ms frames
    assert meter.voice_cache == {"hits": 1, "characters": len(LINE)}
    assert not cache._rendering


def test_the_cache_is_on_disk_and_keyed_by_voice_pace_and_text(tmp_path):
    async def fill():
        first = _cache(tmp_path)
        assert await first.render(LINE) is True

    asyncio.run(fill())
    again = _cache(tmp_path, Synth(fail=True))                                 # a new process: read from disk, the voice is never asked
    assert again.get(LINE) is not None and again.get(" " + LINE + " ") is not None
    assert _cache(tmp_path, identity=("sarvam", "bulbul:v4-flash", "shubh_enhi_companion", "default", RATE)).get(LINE) is None      # another voice
    assert _cache(tmp_path, identity=("sarvam", "bulbul:v4-flash", "shubh_enhi_ads", 0.9, RATE)).get(LINE) is None                  # another pace
    assert again.get(fillers.STAGES[0][1]) is None                             # another line


def test_a_line_that_is_not_listed_is_never_rendered_stored_or_returned(tmp_path):
    async def go():
        synth = Synth()
        cache = _cache(tmp_path, synth)
        text = "So in your payments project, how did you handle retries?"
        cache.want(text)
        assert await cache.render(text) is False
        return synth, cache.get(text)

    synth, got = asyncio.run(go())
    assert synth.asked == [] and got is None and not list(tmp_path.iterdir())


def test_a_voice_error_leaves_the_line_uncached_and_it_stops_being_tried(tmp_path):
    async def go():
        synth = Synth(fail=True)
        cache = _cache(tmp_path, synth)
        for _ in range(MAX_FAILURES + 2):
            cache.want(LINE)
            await asyncio.gather(*cache._rendering.values())
        return synth, cache.get(LINE)

    synth, got = asyncio.run(go())
    assert got is None and len(synth.asked) == MAX_FAILURES and not [p for p in tmp_path.iterdir() if p.suffix == ".pcm"]


def test_a_corrupt_or_implausible_file_is_a_miss_and_is_removed(tmp_path):
    cache = _cache(tmp_path)
    tmp_path.mkdir(exist_ok=True)
    cache._path(LINE).write_bytes(b"not a header\n\x00")
    assert cache.get(LINE) is None and not cache._path(LINE).exists()
    cache._path(LINE).write_bytes(b'{"text": "another line", "sample_rate": 24000, "num_channels": 1}\n\x00\x00')
    assert cache.get(LINE) is None                                             # the file is not this line's audio

    async def long():
        return await _cache(tmp_path, Synth(seconds=31)).render(LINE)
    assert asyncio.run(long()) is False                                        # a 31 s rendering of a short line is not believed


def test_a_cache_that_cannot_write_its_directory_just_never_caches(tmp_path):
    blocked = tmp_path / "file"
    blocked.write_text("x")                                                    # the "directory" is a file

    async def go():
        cache = _cache(blocked)
        assert cache.get(LINE) is None
        return await cache.render(LINE), cache.get(LINE)

    assert asyncio.run(go()) == (False, None)


# ---------------------------------------------------------------- the speaker and the agent fall back to normal synthesis

class Handle:
    async def wait_for_playout(self):
        pass


def _session(calls):
    def say(text, **kw):
        calls.append((text, kw))
        return Handle()
    return SimpleNamespace(say=say, usage=SimpleNamespace(model_usage=[SimpleNamespace(type="tts_usage", characters_count=7, audio_duration=1.0)]))


def test_the_speaker_plays_a_cached_line_and_synthesises_on_a_miss_an_error_or_with_no_cache(tmp_path):
    async def go():
        calls: list = []
        cache = _cache(tmp_path)
        speaker = LiveKitSpeaker(_session(calls), None, cache=cache)
        await speaker.say(LINE)                                                # a miss: normal synthesis, and a rendering for next time
        await asyncio.gather(*cache._rendering.values())
        await speaker.say(LINE)                                                # now from the cache
        speaker.backchannel(LINE)
        await speaker.say("Something the model wrote just now.")              # never cached

        class Broken:
            def get(self, text):
                raise RuntimeError("disk gone")
        broken = LiveKitSpeaker(_session(calls), None, cache=Broken())
        await broken.say(LINE)                                                 # an error: normal synthesis
        await LiveKitSpeaker(_session(calls), None).say(LINE)                  # no cache (the default): exactly as before
        played = [frame async for frame in calls[1][1]["audio"]]
        return calls, played, speaker.voice_usage()

    calls, played, usage = asyncio.run(go())
    assert calls[0] == (LINE, {"allow_interruptions": False})
    assert set(calls[1][1]) == {"allow_interruptions", "audio"} and len(played) == 3
    assert calls[2][1]["allow_interruptions"] is True and calls[2][1]["add_to_chat_ctx"] is False and "audio" in calls[2][1]
    assert calls[3][1] == calls[4][1] == calls[5][1] == {"allow_interruptions": False}
    assert usage == {"stt_seconds": 0.0, "tts_characters": 7, "tts_audio_seconds": 1.0}


async def _sentences(*chunks):
    for chunk in chunks:
        yield chunk


def test_with_no_cache_the_agents_voice_node_is_the_librarys_own(monkeypatch):
    seen = []
    monkeypatch.setattr(Agent.default, "tts_node", staticmethod(lambda agent, text, settings: seen.append((agent, text, settings)) or "the library's stream"))
    agent = SimpleNamespace(voice_cache=None)
    assert InterviewerAgent.tts_node(agent, "text", "settings") == "the library's stream" and seen == [(agent, "text", "settings")]


def test_the_voice_node_plays_cached_opening_sentences_and_hands_the_rest_of_the_reply_to_the_voice_unchanged(tmp_path, monkeypatch):
    voiced: list[list[str]] = []

    async def library_tts(agent, text, settings):
        got = [chunk async for chunk in text]
        voiced.append(got)
        for chunk in got:
            yield f"voice:{chunk}"
    monkeypatch.setattr(Agent.default, "tts_node", staticmethod(library_tts))

    async def go():
        cache = _cache(tmp_path)
        await cache.render(LINE)
        agent = SimpleNamespace(voice_cache=cache)
        run = lambda *chunks: InterviewerAgent._tts_with_cache(agent, _sentences(*chunks), None)      # noqa: E731
        filler_then_answer = [f async for f in run(LINE + " ", "Sure, a hash map works. ", LINE + " ", "Go on. ")]
        only_fixed = [f async for f in run(LINE + " ")]
        not_cached_yet = [f async for f in run(fillers.STAGES[0][1] + " ", "Then this. ")]
        await asyncio.gather(*cache._rendering.values())
        return filler_then_answer, only_fixed, not_cached_yet, cache

    filler_then_answer, only_fixed, not_cached_yet, cache = asyncio.run(go())
    cached = [f for f in filler_then_answer if not isinstance(f, str)]
    assert len(cached) == 3 and filler_then_answer[3:] == ["voice:Sure, a hash map works. ", f"voice:{LINE} ", "voice:Go on. "]
    assert voiced[0] == ["Sure, a hash map works. ", LINE + " ", "Go on. "]      # after the first uncached sentence everything goes to the voice, in order
    assert len(only_fixed) == 3 and all(not isinstance(f, str) for f in only_fixed)
    assert not_cached_yet == [f"voice:{fillers.STAGES[0][1]} ", "voice:Then this. "]      # a miss is spoken normally ...
    assert cache.get(fillers.STAGES[0][1]) is not None                                    # ... and is there next time


def test_a_cache_that_raises_inside_the_voice_node_costs_no_sentence(monkeypatch):
    async def library_tts(agent, text, settings):
        async for chunk in text:
            yield f"voice:{chunk}"
    monkeypatch.setattr(Agent.default, "tts_node", staticmethod(library_tts))

    class Broken:
        def get(self, text):
            raise RuntimeError("disk gone")

    async def go():
        return [f async for f in InterviewerAgent._tts_with_cache(SimpleNamespace(voice_cache=Broken()), _sentences("One. ", "Two. "), None)]

    assert asyncio.run(go()) == ["voice:One. ", "voice:Two. "]


# ---------------------------------------------------------------- the worker builds it only when asked to

def test_the_worker_builds_no_cache_by_default_and_a_cache_that_cannot_be_built_is_no_cache(tmp_path):
    tts = SimpleNamespace(provider="sarvam", model="bulbul:v4-flash", sample_rate=RATE, synthesize=lambda text: None)
    off = SimpleNamespace(interviewer_voice_cache=False, interviewer_voice_cache_dir="")
    on = SimpleNamespace(interviewer_voice_cache=True, interviewer_voice_cache_dir=str(tmp_path))
    assert worker.build_voice_cache(off, tts, voice="v", pace=None, blueprint=blueprint()) is None
    assert worker.build_voice_cache(SimpleNamespace(), tts, voice="v", pace=None, blueprint=blueprint()) is None
    cache = worker.build_voice_cache(on, tts, voice="shubh_enhi_ads", pace=0.9, blueprint=blueprint())
    assert isinstance(cache, VoiceCache) and cache.directory == tmp_path and cache.is_listed(BILLING_END_LINE) and cache.is_listed(STT_DEAD_LINE)
    other = worker.build_voice_cache(on, tts, voice="shubh_enhi_ads", pace=None, blueprint=blueprint())
    assert cache.key(LINE) != other.key(LINE)
    assert worker.build_voice_cache(on, tts, voice="v", pace=None, blueprint=object()) is not None      # an odd blueprint still has the fixed lines
