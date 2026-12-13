"""The candidate's preferences (language, voice, pace) from the live context, and the two start-of-round settings of the cost work
(the wait for the candidate, when the fallback model joins the race). Fakes only: no voice, no model, no room."""
import asyncio
from types import SimpleNamespace

import pytest

from app.config import Settings
from app.interviewer import voices, worker
from app.interviewer.prompts import REPLY_LANGUAGE_NOTES, reply_language_note, talker_prefix
from app.interviewer.voices import Preferences, build_tts_for, build_voice, preferences_of, tts_pace, tts_voice
from tests.interviewer.fixtures import blueprint, context


# --- reading the block -------------------------------------------------------------------------------------------------------------

def test_a_context_without_preferences_reads_as_todays_behaviour():
    for ctx in (None, {}, {"preferences": None}, {"preferences": "hinglish"}, {"preferences": ["hi"]}, {"preferences": {}}):
        assert preferences_of(ctx) == Preferences("en", "neutral", "normal"), ctx


def test_each_known_value_is_read_and_an_unknown_one_falls_back_for_that_field_only():
    assert preferences_of({"preferences": {"language": "hinglish", "voice": "warm", "pace": "slower"}}) == Preferences("hinglish", "warm", "slower")
    assert preferences_of({"preferences": {"language": " HI ", "voice": "Crisp", "pace": "FASTER"}}) == Preferences("hi", "crisp", "faster")
    mixed = preferences_of({"preferences": {"language": "tamil", "voice": 7, "pace": "faster", "theme": "dark"}})
    assert mixed == Preferences("en", "neutral", "faster")


def test_reading_preferences_never_raises_on_a_context_of_the_wrong_shape():
    class Odd:
        def get(self, key):
            raise RuntimeError("not a dict")
    assert preferences_of(Odd()) == Preferences() and preferences_of(42) == Preferences()


# --- the voice ---------------------------------------------------------------------------------------------------------------------

def _sarvam(**over):
    return SimpleNamespace(**{**dict(interviewer_tts_provider="sarvam", sarvam_tts_voice="shubh_enhi_ads", sarvam_tts_voice_warm="shubh_enhi_companion",
                                     sarvam_tts_voice_crisp="shubh_enhi_banking", sarvam_tts_model="bulbul:v4-flash", sarvam_api_key="k",
                                     sarvam_tts_min_buffer_size=30, interviewer_tts_pace_slower=0.9, interviewer_tts_pace_faster=1.1), **over})


def _deepgram(**over):
    return SimpleNamespace(**{**dict(interviewer_tts_provider="deepgram", interviewer_tts_voice="aura-2-orion-en", interviewer_tts_voice_warm="aura-2-arcas-en",
                                     interviewer_tts_voice_crisp="aura-2-apollo-en", deepgram_api_key="d", deepgram_mip_opt_out=True,
                                     interviewer_tts_pace_slower=0.9, interviewer_tts_pace_faster=1.1), **over})


def test_a_voice_choice_picks_that_providers_voice_and_neutral_or_an_empty_setting_keeps_the_configured_one():
    s, d = _sarvam(), _deepgram()
    assert tts_voice(s, None) == tts_voice(s, None, Preferences()) == "shubh_enhi_ads"
    assert tts_voice(s, None, Preferences(voice="warm")) == "shubh_enhi_companion"
    assert tts_voice(s, None, Preferences(voice="crisp")) == "shubh_enhi_banking"
    assert tts_voice(d, None, Preferences(voice="warm")) == "aura-2-arcas-en" and tts_voice(d, None, Preferences(voice="crisp")) == "aura-2-apollo-en"
    assert tts_voice(_sarvam(sarvam_tts_voice_warm="  "), None, Preferences(voice="warm")) == "shubh_enhi_ads"
    bare = SimpleNamespace(interviewer_tts_provider="sarvam", sarvam_tts_voice="shubh_enhi_ads")        # settings from before the choice existed
    assert tts_voice(bare, None, Preferences(voice="crisp")) == "shubh_enhi_ads"


def test_the_voice_stays_male_whatever_the_candidate_chose():
    """Decided 2026-10-16: every interviewer is a man. The defaults for warm and crisp are male voices of the same catalogue."""
    defaults = Settings.model_fields
    for name in ("sarvam_tts_voice", "sarvam_tts_voice_warm", "sarvam_tts_voice_crisp"):
        assert defaults[name].default.startswith("shubh_"), name
    assert defaults["interviewer_tts_voice_warm"].default == "aura-2-arcas-en" and defaults["interviewer_tts_voice_crisp"].default == "aura-2-apollo-en"


def test_pace_is_a_speed_only_for_slower_or_faster_and_only_inside_the_providers_range():
    s = _sarvam()
    assert tts_pace(s) is None and tts_pace(s, Preferences()) is None
    assert tts_pace(s, Preferences(pace="slower")) == 0.9 and tts_pace(s, Preferences(pace="faster")) == 1.1
    assert tts_pace(_sarvam(interviewer_tts_pace_slower=1.0), Preferences(pace="slower")) is None       # 1.0 is no change: ask for nothing
    assert tts_pace(_sarvam(interviewer_tts_pace_faster=3.0), Preferences(pace="faster")) is None       # out of range: normal speed
    assert tts_pace(_sarvam(interviewer_tts_pace_faster="fast"), Preferences(pace="faster")) is None
    assert Settings.model_fields["interviewer_tts_pace_slower"].default == 0.9 and Settings.model_fields["interviewer_tts_pace_faster"].default == 1.1


def test_the_plugins_get_the_pace_only_when_one_was_chosen():
    plain = build_tts_for(_sarvam(), "shubh_enhi_ads")
    slow = build_tts_for(_sarvam(), "shubh_enhi_companion", 0.9)
    assert slow._opts.pace == 0.9 and slow._opts.speaker == "shubh_enhi_companion"
    assert plain._opts.pace != 0.9 and plain._opts.speaker == "shubh_enhi_ads"
    assert isinstance(slow._opts.word_tokenizer, voices.WholeSentenceTokenizer)                         # the sentence-at-once tokenizer is kept
    fast = build_tts_for(_deepgram(), "aura-2-apollo-en", 1.1)
    assert fast._opts.speed == 1.1 and fast._opts.model == "aura-2-apollo-en"


def test_no_preference_builds_exactly_the_voice_that_was_built_before(monkeypatch):
    built: list[tuple] = []
    monkeypatch.setattr(voices, "build_tts_for", lambda settings, voice, pace=None: built.append((voice, pace)) or "tts")
    assert build_voice(_sarvam(), None) == ("tts", "shubh_enhi_ads", None)
    assert build_voice(_sarvam(), None, Preferences()) == ("tts", "shubh_enhi_ads", None)
    assert built == [("shubh_enhi_ads", None), ("shubh_enhi_ads", None)]


def test_a_voice_or_pace_the_plugin_refuses_falls_back_to_the_configured_voice_at_normal_speed(monkeypatch, caplog):
    built: list[tuple] = []

    def build(settings, voice, pace=None):
        built.append((voice, pace))
        if (voice, pace) != ("shubh_enhi_ads", None):
            raise ValueError("unknown speaker")
        return "tts"
    monkeypatch.setattr(voices, "build_tts_for", build)
    with caplog.at_level("WARNING"):
        assert build_voice(_sarvam(), None, Preferences(voice="warm", pace="faster")) == ("tts", "shubh_enhi_ads", None)
    assert built == [("shubh_enhi_companion", 1.1), ("shubh_enhi_ads", None)] and "voice preference refused" in caplog.text


def test_a_chosen_voice_and_pace_are_built_once_and_returned(monkeypatch):
    built: list[tuple] = []
    monkeypatch.setattr(voices, "build_tts_for", lambda settings, voice, pace=None: built.append((voice, pace)) or "tts")
    assert build_voice(_deepgram(), None, Preferences(voice="crisp", pace="slower")) == ("tts", "aura-2-apollo-en", 0.9)
    assert built == [("aura-2-apollo-en", 0.9)]


# --- the speech-to-text ------------------------------------------------------------------------------------------------------------

STT = dict(interviewer_stt_keyterms=True, sarvam_api_key="v", sarvam_stt_stream_type="balanced", sarvam_stt_min_silence_ms=None,
           sarvam_stt_mode="codemix", sarvam_stt_language="en-IN", sarvam_stt_language_hindi="hi-IN", deepgram_api_key="d", deepgram_mip_opt_out=True)


def test_hinglish_and_hindi_are_heard_with_the_hindi_language_code_and_english_as_before(monkeypatch):
    monkeypatch.setattr(worker, "stt_keyterms", lambda context, blueprint: ["Relay"])
    s = SimpleNamespace(**STT, interviewer_stt_provider="sarvam")
    for prefs in (None, Preferences(), Preferences(language="en", voice="warm", pace="faster")):
        heard = worker.build_stt(s, {}, {}, prefs) if prefs is not None else worker.build_stt(s, {}, {})
        assert heard._opts.language == "en-IN" and heard._opts.mode == "codemix"
    for language in ("hinglish", "hi"):
        heard = worker.build_stt(s, {}, {}, Preferences(language=language))
        assert heard._opts.language == "hi-IN" and heard._opts.mode == "codemix"                          # the mode stays the configured one
        assert heard._opts.prompt == "Names and terms in this conversation: Relay."
    assert Settings.model_fields["sarvam_stt_language_hindi"].default == "hi-IN"


def test_an_empty_hindi_language_setting_keeps_the_configured_language():
    s = SimpleNamespace(**{**STT, "sarvam_stt_language_hindi": "", "interviewer_stt_keyterms": False}, interviewer_stt_provider="sarvam")
    assert worker.build_stt(s, {}, {}, Preferences(language="hi"))._opts.language == "en-IN"


def test_deepgram_listens_in_its_multilingual_mode_without_keyterms_for_hinglish(monkeypatch):
    monkeypatch.setattr(worker, "stt_keyterms", lambda context, blueprint: ["Relay"])
    made: list[dict] = []
    monkeypatch.setattr(worker.deepgram, "STT", lambda **kw: made.append(kw) or "stt")
    s = SimpleNamespace(**STT, interviewer_stt_provider="deepgram")
    assert worker.build_stt(s, {}, {}, Preferences(language="hinglish")) == "stt"
    assert worker.build_stt(s, {}, {}) == "stt"
    assert made[0]["language"] == "multi" and "keyterm" not in made[0]
    assert made[1]["language"] == "en-IN" and made[1]["keyterm"] == ["Relay"]


def test_a_language_the_plugin_refuses_is_heard_as_configured_and_never_stops_the_round(monkeypatch, caplog):
    made: list[str] = []

    def stt(**kw):
        made.append(kw["language"])
        if kw["language"] == "hi-IN":
            raise ValueError("language not supported")
        return "stt"
    monkeypatch.setattr(worker.sarvam, "STTRealtime", stt)
    s = SimpleNamespace(**{**STT, "interviewer_stt_keyterms": False}, interviewer_stt_provider="sarvam")
    with caplog.at_level("WARNING"):
        assert worker.build_stt(s, {}, {}, Preferences(language="hi")) == "stt"
    assert made == ["hi-IN", "en-IN"] and "refused the hi preference" in caplog.text


# --- the talker's reply language ---------------------------------------------------------------------------------------------------

def test_english_no_preference_or_an_unknown_language_leave_the_talkers_prefix_byte_for_byte():
    before = talker_prefix(blueprint(), context())
    for prefs in ({"language": "en"}, {}, None, {"language": "tamil"}, {"language": 3}, "hinglish"):
        assert reply_language_note({"preferences": prefs}) == ""
        assert talker_prefix(blueprint(), {**context(), "preferences": prefs}) == before, prefs
    assert reply_language_note(None) == "" and reply_language_note({}) == ""


@pytest.mark.parametrize("language", ["hinglish", "hi"])
def test_a_hinglish_or_hindi_choice_adds_one_line_and_changes_nothing_else(language):
    before = talker_prefix(blueprint(), context())
    after = talker_prefix(blueprint(), {**context(), "preferences": {"language": language.upper() + " "}})
    note = REPLY_LANGUAGE_NOTES[language]
    assert note in after and after.replace("\n\n" + note, "", 1) == before
    assert "Latin letters only" in note and "English" in note                                             # the script guard and the problem's wording stay
    assert after.index(note) < after.index("Request policies")                                            # in the stable part, before the round's plan


# --- the wait for the candidate ----------------------------------------------------------------------------------------------------

GRACE = 7.5


class _Bridge:
    def __init__(self, in_grace=False):
        self.in_grace, self.asked = in_grace, []

    async def wait_ready(self, timeout):
        self.asked.append(timeout)
        if timeout == GRACE:
            return self.in_grace
        await asyncio.sleep(timeout)
        return False


class _Run:
    ended_run = None
    started = False

    async def start(self, saved):
        self.started = True


class _Store:
    async def load_run(self, session_id):
        return None


def _begin(bridge, run, monkeypatch, **kw):
    async def unchanged(session_id, loaded):
        return False
    monkeypatch.setattr(worker, "blueprint_changed", unchanged)
    return asyncio.run(worker.begin_when_candidate_arrives(bridge=bridge, run=run, store=_Store(), session_id="s1", blueprint={},
                                                           wait_s=0.01, grace_s=GRACE, **kw))


def test_the_interviewer_waits_three_minutes_for_the_candidate_by_default_and_the_setting_has_a_floor():
    assert worker.WAIT_FOR_CANDIDATE_S == 180.0 == Settings.model_fields["interviewer_wait_for_candidate_seconds"].default
    base = dict(EXA_API_KEY="x", MONGODB_URL="mongodb://x", INTERNAL_API_KEY="k")
    assert Settings(_env_file=None, **base, INTERVIEWER_WAIT_FOR_CANDIDATE_SECONDS=900).interviewer_wait_for_candidate_seconds == 900
    with pytest.raises(Exception):
        Settings(_env_file=None, **base, INTERVIEWER_WAIT_FOR_CANDIDATE_SECONDS=5)


def test_a_round_that_went_live_as_the_wait_ran_out_gets_the_grace_period_for_its_hello(monkeypatch):
    async def live():
        return True
    bridge, run = _Bridge(in_grace=True), _Run()
    assert _begin(bridge, run, monkeypatch, is_live=live) == "started" and run.started and bridge.asked[-1] == GRACE
    late = _Bridge(in_grace=False)
    assert _begin(late, _Run(), monkeypatch, is_live=live) == "nobody" and late.asked[-1] == GRACE


def test_a_round_that_is_not_live_and_has_nobody_in_the_room_ends_the_wait_with_no_grace(monkeypatch):
    asked: list[int] = []

    async def not_live():
        asked.append(1)
        return False
    bridge, run = _Bridge(in_grace=True), _Run()
    assert _begin(bridge, run, monkeypatch, is_live=not_live) == "nobody" and not run.started
    assert GRACE not in bridge.asked and asked == [1]
    assert _begin(_Bridge(in_grace=True), _Run(), monkeypatch) == "nobody"                                 # no live check given: as before


def test_a_candidate_in_the_room_needs_no_live_check(monkeypatch):
    async def never():
        raise AssertionError("the API is not asked when the candidate is already in the room")
    bridge = _Bridge(in_grace=True)
    assert _begin(bridge, _Run(), monkeypatch, candidate_present=lambda: True, is_live=never) == "started"


# --- when the fallback model joins the race ----------------------------------------------------------------------------------------

def test_the_fallback_joins_at_the_talker_timeout_unless_the_race_setting_says_otherwise():
    s = SimpleNamespace(interviewer_talker_timeout_seconds=3.0, interviewer_talker_deadline_seconds=32.0)
    old = worker.round_pacing(s)
    assert old.hedge_after_s == 3.0 and old.deadline_s == 32.0
    unset = worker.round_pacing(SimpleNamespace(**vars(s), interviewer_fallback_race_after_seconds=None))
    assert unset == old
    later = worker.round_pacing(SimpleNamespace(**vars(s), interviewer_fallback_race_after_seconds=4.5))
    assert later.hedge_after_s == 4.5
    assert (later.filler_after_s, later.deadline_s, later.retry_gap_s) == (old.filler_after_s, old.deadline_s, old.retry_gap_s)   # only the race moves
    assert Settings.model_fields["interviewer_fallback_race_after_seconds"].default is None


# --- the voice meter's event -------------------------------------------------------------------------------------------------------

class _Session:
    def __init__(self):
        self.handlers = {}

    def on(self, name):
        def register(fn):
            self.handlers[name] = fn
            return fn
        return register


def _wired(run):
    from app.interviewer.agent import wire_session_events
    session = _Session()
    wire_session_events(session, run)
    return session.handlers["session_usage_updated"]


def _run(**over):
    quiet = lambda *a: None  # noqa: E731
    return SimpleNamespace(**{**dict(on_user_transcript=quiet, on_conversation_item=quiet, on_agent_state=quiet, on_user_state=quiet), **over})


def test_the_librarys_usage_update_reaches_the_run():
    seen: list = []
    handler = _wired(_run(on_voice_usage=seen.append))
    usage = SimpleNamespace(model_usage=[])
    handler(SimpleNamespace(usage=usage))
    handler(SimpleNamespace())                                # an event without the field
    assert seen == [usage, None]


def test_a_run_that_cannot_take_the_usage_never_breaks_the_session():
    def boom(usage):
        raise RuntimeError("meter down")
    _wired(_run(on_voice_usage=boom))(SimpleNamespace(usage=object()))
    _wired(_run())(SimpleNamespace(usage=object()))           # a run with no such method at all
