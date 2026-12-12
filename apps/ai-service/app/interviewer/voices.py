"""The interviewer's voice: Deepgram Aura-2 voices by default (a Flux voice name, e.g. the Indian-English ones, still works).
Every interviewer is a man (decided 2026-10-16): the male voice always, and a blueprint prepared before that with a woman's
name (`blueprint/prompts.py: INTERVIEWER_NAMES` was mixed) is run under a man's name (`male_persona`)."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from livekit.agents import utils
from livekit.agents.tokenize import tokenizer as _tokenizer
from livekit.plugins import deepgram, sarvam

logger = logging.getLogger(__name__)

FEMALE = frozenset({"female", "woman", "f"})
MALE = frozenset({"male", "man", "m"})
# First names of the women in the interviewer pool; "Kaur" settles the unisex "Harpreet".
FEMALE_FIRST_NAMES = frozenset({"ananya", "priya", "meera", "sneha", "aisha", "neha", "divya", "kavya", "ishita", "pooja", "lakshmi",
                                "tanvi", "nandini", "ritika", "shreya", "zoya", "anjali"})
FEMALE_SURNAMES = frozenset({"kaur"})


def persona_gender(persona: dict[str, Any] | None) -> str:
    """"female" or "male": the persona's own `gender` if it says one, otherwise judged from its name."""
    persona = persona or {}
    stated = str(persona.get("gender") or "").strip().lower()
    if stated in FEMALE:
        return "female"
    if stated in MALE:
        return "male"
    parts = str(persona.get("name") or "").lower().split()
    if parts and (parts[0] in FEMALE_FIRST_NAMES or parts[-1] in FEMALE_SURNAMES):
        return "female"
    return "male"


def uses_sarvam(settings: Any) -> bool:
    return str(settings.interviewer_tts_provider).strip().lower() == "sarvam"


@dataclass(frozen=True)
class Preferences:
    """What the candidate chose for the round (the live context's `preferences`, added by the API 2026-12-12). The defaults are today's behaviour."""
    language: str = "en"         # "en" | "hinglish" | "hi"
    voice: str = "neutral"       # "warm" | "neutral" | "crisp"
    pace: str = "normal"         # "slower" | "normal" | "faster"


LANGUAGES, VOICES, PACES = ("en", "hinglish", "hi"), ("warm", "neutral", "crisp"), ("slower", "normal", "faster")


def preferences_of(context: Any) -> Preferences:
    """The candidate's preferences out of the live context. A missing block, a wrong type or an unknown value each fall back to the default for
    that one field. Never raises: an API that does not send preferences yet, or sends new values, must not stop a round."""
    try:
        raw = (context or {}).get("preferences") or {}
        if not isinstance(raw, dict):
            return Preferences()

        def pick(key: str, allowed: tuple[str, ...], default: str) -> str:
            value = raw.get(key)
            value = value.strip().lower() if isinstance(value, str) else ""
            return value if value in allowed else default
        return Preferences(pick("language", LANGUAGES, "en"), pick("voice", VOICES, "neutral"), pick("pace", PACES, "normal"))
    except Exception:  # noqa: BLE001
        return Preferences()


def tts_voice(settings: Any, persona: dict[str, Any] | None, prefs: Preferences | None = None) -> str:
    """The male voice: every interviewer is a man. A candidate who chose a warm or crisp voice gets the male voice configured for that choice
    (SARVAM_TTS_VOICE_WARM / _CRISP, INTERVIEWER_TTS_VOICE_WARM / _CRISP); "neutral", no choice, or an empty setting keep the configured voice."""
    base = settings.sarvam_tts_voice if uses_sarvam(settings) else settings.interviewer_tts_voice
    choice = (prefs or Preferences()).voice
    if choice not in ("warm", "crisp"):
        return base
    name = getattr(settings, ("sarvam_tts_voice_" if uses_sarvam(settings) else "interviewer_tts_voice_") + choice, "")
    return str(name).strip() or base


def tts_pace(settings: Any, prefs: Preferences | None = None) -> float | None:
    """The voice's speed multiplier for the candidate's pace choice, or None for the provider's normal speed."""
    choice = (prefs or Preferences()).pace
    if choice not in ("slower", "faster"):
        return None
    try:
        value = float(getattr(settings, "interviewer_tts_pace_" + choice, 0.9 if choice == "slower" else 1.1))
    except (TypeError, ValueError):
        return None
    return value if 0.7 <= value <= 1.5 and value != 1.0 else None


def male_persona(persona: dict[str, Any] | None, seed: str) -> dict[str, Any]:
    """The persona to run: a woman's (from a blueprint prepared when the pool was mixed) gets a man's name, the same one every
    time for this round, put in place of her first name wherever the persona text uses it."""
    persona = dict(persona or {})
    if persona_gender(persona) == "male":
        return persona
    from app.blueprint.stages import name_options      # the prep pool and its seeded pick
    old_first = str(persona.get("name") or "").split(" ")[0]
    name = name_options(f"live:{seed}", k=1)[0]
    first = name.split(" ")[0]
    out = {k: (v.replace(old_first, first) if old_first and isinstance(v, str) else v) for k, v in persona.items()}
    out["name"] = name
    out.pop("gender", None)
    return out


class _EachPushIsASentence(_tokenizer.SentenceStream):
    """Hands every pushed chunk to the voice at once. LiveKit's default sentence stream keeps the last sentence back until the next
    one has started (it cannot know a period ends a sentence), so the first sentence of a reply was only spoken after the model had
    finished writing the second."""

    def __init__(self) -> None:
        super().__init__()
        self._segment_id = utils.shortuuid()

    def push_text(self, text: str) -> None:
        self._check_not_closed()
        if text.strip():
            self._event_ch.send_nowait(_tokenizer.TokenData(token=text.strip(), segment_id=self._segment_id))

    def flush(self) -> None:
        self._segment_id = utils.shortuuid()

    def end_input(self) -> None:
        self.flush()
        self._do_close()

    async def aclose(self) -> None:
        self._do_close()


class WholeSentenceTokenizer(_tokenizer.SentenceTokenizer):
    """For text that arrives one finished sentence per push: InterviewerAgent.llm_node yields only sentences the leak guard has passed,
    and session.say() pushes one whole line. Not for a stream of arbitrary token fragments."""

    def tokenize(self, text: str, *, language: str | None = None) -> list[str]:
        return [text.strip()] if text.strip() else []

    def stream(self, *, language: str | None = None) -> _tokenizer.SentenceStream:
        return _EachPushIsASentence()


def build_tts_for(settings: Any, voice: str, pace: float | None = None):
    """The voice. `pace` is the speed multiplier of a candidate who asked for slower or faster speech (livekit-plugins-sarvam 1.8.13 `pace`,
    0.5-2.0 for bulbul:v4-flash; livekit-plugins-deepgram 1.8.13 `speed`, 0.7-1.5); None leaves the provider's own default untouched."""
    if uses_sarvam(settings):
        extra: dict[str, Any] = {} if pace is None else {"pace": pace}
        tts = sarvam.TTS(model=settings.sarvam_tts_model, target_language_code="en-IN", speaker=voice,
                         api_key=settings.sarvam_api_key, speech_sample_rate=24000,
                         min_buffer_size=getattr(settings, "sarvam_tts_min_buffer_size", 30), **extra)
        # The plugin builds its own sentence tokenizer and offers no argument for it; each stream copies the options when it starts.
        tts._opts.word_tokenizer = WholeSentenceTokenizer()
        return tts
    return build_tts(voice, settings.deepgram_api_key, settings.deepgram_mip_opt_out, speed=pace)


def build_tts(voice: str, api_key: str, mip_opt_out: bool = True, speed: float | None = None):
    """`flux-*` voices speak through the v2 endpoint; anything else is an Aura voice on the v1 endpoint. Candidates'
    speech is personal data, so by default Deepgram's model-improvement programme is opted out of."""
    extra: dict[str, Any] = {} if speed is None else {"speed": speed}
    if voice.startswith("flux-"):
        return deepgram.TTSv2(model=voice, api_key=api_key, mip_opt_out=mip_opt_out, **extra)
    return deepgram.TTS(model=voice, api_key=api_key, mip_opt_out=mip_opt_out, **extra)


def build_voice(settings: Any, persona: dict[str, Any] | None, prefs: Preferences | None = None):
    """(tts, voice name, pace) for the round. The candidate's voice and pace choices are tried first; if the provider's plugin refuses them (a
    voice name the model does not have, a pace out of its range) the configured voice at normal speed is used and the refusal is logged: a
    preference must never stop a round from starting."""
    base = tts_voice(settings, persona)
    voice, pace = tts_voice(settings, persona, prefs), tts_pace(settings, prefs)
    if (voice, pace) != (base, None):
        try:
            return build_tts_for(settings, voice, pace), voice, pace
        except Exception as exc:  # noqa: BLE001 - any refusal: fall back to what worked before preferences existed
            logger.warning("voice preference refused (voice %s, pace %s): %s; using the configured voice", voice, pace, exc)
    return build_tts_for(settings, base), base, None
