"""What a live round used and an estimate of what it cost (audit 2026-12-12, cost plan C1).

A cost record, never a score: it is stored on the run document (`live_runs.cost`, written with every checkpoint and at the end) and read by the
trace tool. It goes into no evaluation contract and nothing the candidate sees.

What is metered, and where each number comes from:
  - model usage per role, from the usage OpenRouter returns with every answer (`llm.OpenRouterChat.on_usage`): talker, fallback (the model raced
    against a slow talker), director, checks (the small JSON checks that share the talker's model) and warm_up;
  - streams that were closed before their end (the losing side of the fallback race, a reply the candidate cut): no usage comes back for these, so
    only their count and an estimate of the prompt they sent are kept;
  - speech-to-text seconds and spoken characters, from the voice library's own usage (`AgentSession.usage`, livekit-agents 1.8.13);
  - agent room seconds, from the worker's connect to the end of the round;
  - seconds of detected candidate speech (the local voice detector), kept only to show how much of the open-microphone time was speech.

The estimate multiplies those by the price table below. The defaults are LIST prices read on 2026-12-12 and can be set in the environment (COST_*);
a provider's invoice is the truth, the estimate is not."""
from __future__ import annotations

import time
from dataclasses import asdict, dataclass
from typing import Any, Callable

COST_VERSION = "cost1"
ROLES = ("talker", "fallback", "director", "checks", "warm_up")
PRICES_AS_OF = "2026-12-12"


@dataclass(frozen=True)
class Prices:
    """List prices (2026-12-12). INR for Sarvam, USD for the rest; `inr_per_usd` converts."""
    sarvam_stt_inr_per_minute: float = 0.49             # Saaras realtime
    sarvam_tts_inr_per_10k_chars: float = 20.0          # Bulbul v4 Flash
    deepgram_stt_usd_per_minute: float = 0.0048         # nova-3, streaming
    deepgram_tts_usd_per_1k_chars: float = 0.030        # Aura-2
    livekit_agent_usd_per_minute: float = 0.01          # LiveKit Cloud agent session minutes (0 when the worker runs on your own server)
    inr_per_usd: float = 92.0
    # Only for calls whose answer carried no `cost` and for streams closed before their end: the price cap the interviewer routes under
    # (llm.PROVIDER_ROUTING max_price), so these two lines are upper bounds.
    llm_usd_per_m_prompt: float = 0.3
    llm_usd_per_m_completion: float = 1.2

    @classmethod
    def from_settings(cls, settings: Any) -> "Prices":
        """The price table from the COST_* settings; a missing or unusable setting keeps the list price."""
        values: dict[str, float] = {}
        for name in cls.__dataclass_fields__:
            raw = getattr(settings, f"cost_{name}", None)
            try:
                if raw is not None and float(raw) >= 0:
                    values[name] = float(raw)
            except (TypeError, ValueError):
                pass
        return cls(**values)


def _int(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _float(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def _blank_tally() -> dict[str, Any]:
    return {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "cached_tokens": 0, "reasoning_tokens": 0, "cost_usd": 0.0,
            "unpriced_calls": 0, "unpriced_prompt_tokens": 0, "unpriced_completion_tokens": 0, "unfinished": 0, "unfinished_prompt_tokens": 0}


def add_usage(tally: dict[str, Any], usage: dict[str, Any] | None) -> None:
    """One answered call's usage added to a role's tally. `cost` is what OpenRouter says it charged (USD); a call without it is counted as unpriced
    and estimated from its tokens."""
    usage = usage or {}
    prompt, completion = _int(usage.get("prompt_tokens")), _int(usage.get("completion_tokens"))
    tally["calls"] += 1
    tally["prompt_tokens"] += prompt
    tally["completion_tokens"] += completion
    tally["cached_tokens"] += _int((usage.get("prompt_tokens_details") or {}).get("cached_tokens"))
    tally["reasoning_tokens"] += _int((usage.get("completion_tokens_details") or {}).get("reasoning_tokens"))
    if isinstance(usage.get("cost"), (int, float)) and not isinstance(usage.get("cost"), bool):
        tally["cost_usd"] = round(tally["cost_usd"] + float(usage["cost"]), 8)
    else:
        tally["unpriced_calls"] += 1
        tally["unpriced_prompt_tokens"] += prompt
        tally["unpriced_completion_tokens"] += completion


def voice_usage_of(session_usage: Any) -> dict[str, Any]:
    """Speech-to-text seconds and spoken characters out of the voice library's usage summary (`AgentSession.usage` or the `usage` of its
    `session_usage_updated` event: a list of per-model summaries typed "stt_usage" / "tts_usage"). Never raises; unknown shapes count nothing."""
    out = {"stt_seconds": 0.0, "tts_characters": 0, "tts_audio_seconds": 0.0}
    try:
        for entry in getattr(session_usage, "model_usage", None) or []:
            kind = getattr(entry, "type", None)
            if kind == "stt_usage":
                out["stt_seconds"] += _float(getattr(entry, "audio_duration", 0))
            elif kind == "tts_usage":
                out["tts_characters"] += _int(getattr(entry, "characters_count", 0))
                out["tts_audio_seconds"] += _float(getattr(entry, "audio_duration", 0))
    except Exception:  # noqa: BLE001 - a cost reading must never disturb the round
        pass
    return out


class CostMeter:
    """The running totals of one round. Every method is cheap, synchronous and never raises: nothing here may cost the candidate a reply."""

    def __init__(self, *, stt_provider: str | None = None, tts_provider: str | None = None, clock: Callable[[], float] = time.monotonic) -> None:
        self.clock = clock
        self.stt_provider, self.tts_provider = stt_provider, tts_provider
        self.models: dict[str, dict[str, Any]] = {}
        self._last_prompt: dict[str, int] = {}            # the last prompt size seen per role: the estimate for a stream closed before its end
        # Carried from an earlier process of the same round (a restart resumes from the checkpoint) ...
        self._carried = {"stt_seconds": 0.0, "tts_characters": 0, "tts_audio_seconds": 0.0, "agent_seconds": 0.0}
        # ... plus this process's own voice session (its usage is cumulative) and its own time in the room.
        self._voice = {"stt_seconds": 0.0, "tts_characters": 0, "tts_audio_seconds": 0.0}
        self._connected_at: float | None = None
        self.speech_seconds = 0.0
        self.voice_cache = {"hits": 0, "characters": 0}   # fixed lines played from the voice cache (C4): characters the voice was not asked for

    # ------------------------------------------------------------ what is added

    def on_model_usage(self, role: str, kind: str, usage: dict[str, Any] | None) -> None:
        """`llm.OpenRouterChat.on_usage`: kind "call" (an answered request), "warm_up", or "unfinished" (a stream closed before its end;
        `usage` then holds only a `prompt_chars` hint)."""
        try:
            if kind == "warm_up":
                add_usage(self.models.setdefault("warm_up", _blank_tally()), usage)
                return
            tally = self.models.setdefault(role or "other", _blank_tally())
            if kind == "unfinished":
                tally["unfinished"] += 1
                tally["unfinished_prompt_tokens"] += self._last_prompt.get(role) or _int((usage or {}).get("prompt_chars")) // 4
                return
            add_usage(tally, usage)
            if _int((usage or {}).get("prompt_tokens")):
                self._last_prompt[role] = _int(usage.get("prompt_tokens"))
        except Exception:  # noqa: BLE001
            pass

    def on_voice_usage(self, usage: dict[str, Any] | None) -> None:
        """This process's voice usage so far (cumulative: the latest reading replaces the one before; a lower reading is ignored)."""
        try:
            for key in self._voice:
                value = _float((usage or {}).get(key))
                if value > self._voice[key]:
                    self._voice[key] = value if key != "tts_characters" else int(value)
        except Exception:  # noqa: BLE001
            pass

    def add_speech(self, seconds: float) -> None:
        if seconds and seconds > 0:
            self.speech_seconds += float(seconds)

    def on_cached_line(self, text: str) -> None:
        self.voice_cache["hits"] += 1
        self.voice_cache["characters"] += len(text or "")

    def connected(self) -> None:
        """The agent joined the room (the worker calls this once): room minutes count from here."""
        if self._connected_at is None:
            self._connected_at = self.clock()

    # ------------------------------------------------------------ what is kept

    def _agent_seconds(self) -> float:
        own = self.clock() - self._connected_at if self._connected_at is not None else 0.0
        return self._carried["agent_seconds"] + max(own, 0.0)

    def usage(self) -> dict[str, Any]:
        """Everything metered so far, as plain JSON (stored on the checkpoint and at the end)."""
        return {
            "models": {role: dict(tally) for role, tally in self.models.items()},
            "stt_provider": self.stt_provider, "tts_provider": self.tts_provider,
            "stt_seconds": round(self._carried["stt_seconds"] + self._voice["stt_seconds"], 2),
            "tts_characters": int(self._carried["tts_characters"] + self._voice["tts_characters"]),
            "tts_audio_seconds": round(self._carried["tts_audio_seconds"] + self._voice["tts_audio_seconds"], 2),
            "agent_seconds": round(self._agent_seconds(), 1),
            "speech_seconds": round(self.speech_seconds, 1),
            "voice_cache": dict(self.voice_cache),
        }

    def restore(self, saved: dict[str, Any] | None) -> None:
        """Carry on from a stored cost block (`{"usage": ...}` or the usage itself) after a restart. Never raises."""
        try:
            usage = (saved or {}).get("usage") if isinstance((saved or {}).get("usage"), dict) else saved
            if not isinstance(usage, dict):
                return
            for role, tally in (usage.get("models") or {}).items():
                if isinstance(tally, dict):
                    self.models[role] = {**_blank_tally(), **{k: v for k, v in tally.items() if isinstance(v, (int, float))}}
            for key in self._carried:
                self._carried[key] = _float(usage.get(key))
            self._carried["tts_characters"] = _int(usage.get("tts_characters"))
            self.speech_seconds = _float(usage.get("speech_seconds"))
            cache = usage.get("voice_cache") or {}
            self.voice_cache = {"hits": _int(cache.get("hits")), "characters": _int(cache.get("characters"))}
            self.stt_provider = self.stt_provider or usage.get("stt_provider")
            self.tts_provider = self.tts_provider or usage.get("tts_provider")
        except Exception:  # noqa: BLE001
            pass

    def record(self, prices: Prices | None = None) -> dict[str, Any]:
        """The stored cost block: what was used, the estimate, and the prices the estimate was made with."""
        return cost_record(self.usage(), prices or Prices())


# ------------------------------------------------------------ the estimate

def estimate(usage: dict[str, Any], prices: Prices) -> dict[str, Any]:
    """USD and INR per line and in total. Model lines use the cost OpenRouter reported; calls without one, and streams closed before their end,
    are priced at the routing price cap (upper bounds, shown apart)."""
    rate = prices.inr_per_usd or 1.0
    models: dict[str, float] = {}
    unfinished_usd = 0.0
    for role, tally in (usage.get("models") or {}).items():
        unpriced = (_int(tally.get("unpriced_prompt_tokens")) * prices.llm_usd_per_m_prompt
                    + _int(tally.get("unpriced_completion_tokens")) * prices.llm_usd_per_m_completion) / 1_000_000
        models[role] = round(_float(tally.get("cost_usd")) + unpriced, 6)
        unfinished_usd += _int(tally.get("unfinished_prompt_tokens")) * prices.llm_usd_per_m_prompt / 1_000_000
    stt_min, chars = _float(usage.get("stt_seconds")) / 60.0, _int(usage.get("tts_characters"))
    if (usage.get("stt_provider") or "sarvam") == "sarvam":
        stt_usd = stt_min * prices.sarvam_stt_inr_per_minute / rate
    else:
        stt_usd = stt_min * prices.deepgram_stt_usd_per_minute
    if (usage.get("tts_provider") or "sarvam") == "sarvam":
        tts_usd = chars / 10_000 * prices.sarvam_tts_inr_per_10k_chars / rate
    else:
        tts_usd = chars / 1_000 * prices.deepgram_tts_usd_per_1k_chars
    agent_min = _float(usage.get("agent_seconds")) / 60.0
    agent_usd = agent_min * prices.livekit_agent_usd_per_minute
    lines = {"models_usd": round(sum(models.values()), 6), "unfinished_streams_usd_upper": round(unfinished_usd, 6),
             "stt_usd": round(stt_usd, 6), "tts_usd": round(tts_usd, 6), "agent_usd": round(agent_usd, 6)}
    total = sum(lines.values())
    return {**lines, "by_role_usd": models, "total_usd": round(total, 5), "total_inr": round(total * rate, 2),
            "inr_per_agent_minute": round(total * rate / agent_min, 2) if agent_min > 0 else None}


def cost_record(usage: dict[str, Any], prices: Prices, *, derived: str | None = None) -> dict[str, Any]:
    record = {"version": COST_VERSION, "usage": usage, "estimate": estimate(usage, prices),
              "prices": {**asdict(prices), "as_of": PRICES_AS_OF, "kind": "list prices unless overridden (COST_*)"}}
    if derived:
        record["derived"] = derived
    return record


def derive_usage(record: dict[str, Any], *, stt_provider: str | None = None, tts_provider: str | None = None) -> dict[str, Any]:
    """The usage of a stored round that has no cost block (a round from before 2026-12-12, a rehearsal record): model usage from the usage kept on
    its turns and briefs, spoken characters from the interviewer's words, and the span of its turns both as room time and as speech-to-text time
    (an upper bound: the microphone is assumed open throughout). Checks, warm-ups and closed streams were never stored and count nothing."""
    models: dict[str, dict[str, Any]] = {}
    turns = [t for t in record.get("turns") or [] if isinstance(t, dict)]
    chars = 0
    for turn in turns:
        if turn.get("speaker") != "interviewer":
            continue
        if turn.get("spoken") is not False:
            chars += len(str(turn.get("text") or ""))
        if turn.get("usage"):
            add_usage(models.setdefault("talker", _blank_tally()), turn["usage"])
    for brief in record.get("briefs") or []:
        if isinstance(brief, dict) and brief.get("usage"):
            add_usage(models.setdefault("director", _blank_tally()), brief["usage"])
    stamps = [float(t["at"]) for t in turns if isinstance(t.get("at"), (int, float))]
    span = max(stamps) - min(stamps) if len(stamps) > 1 else 0.0
    return {"models": models, "stt_provider": stt_provider, "tts_provider": tts_provider, "stt_seconds": round(span, 2),
            "tts_characters": chars, "tts_audio_seconds": 0.0, "agent_seconds": round(span, 1), "speech_seconds": 0.0,
            "voice_cache": {"hits": 0, "characters": 0}}


def cost_of_record(record: dict[str, Any], prices: Prices, *, stt_provider: str | None = None, tts_provider: str | None = None) -> dict[str, Any]:
    """A record's stored cost block re-priced with `prices`, or one derived from its turns and briefs when it has none."""
    stored = record.get("cost")
    if isinstance(stored, dict) and isinstance(stored.get("usage"), dict):
        return cost_record(stored["usage"], prices, derived=stored.get("derived"))
    return cost_record(derive_usage(record, stt_provider=stt_provider, tts_provider=tts_provider), prices,
                       derived="from stored turns and briefs: no live meter; speech-to-text and room time are the span of the turns")


def lines(cost: dict[str, Any]) -> list[str]:
    """The cost block as text lines for the trace tool. Never raises on a partial block."""
    usage, est = cost.get("usage") or {}, cost.get("estimate") or {}
    out = ["cost per round (an estimate from list prices; the invoices are the truth)"]
    if cost.get("derived"):
        out.append(f"  derived: {cost['derived']}")
    minutes = _float(usage.get("agent_seconds")) / 60.0
    out.append(f"  total: ${_float(est.get('total_usd')):.4f} = Rs {_float(est.get('total_inr')):.2f}"
               + (f" over {minutes:.1f} agent minutes (Rs {_float(est.get('inr_per_agent_minute')):.2f} per minute)" if minutes > 0 else ""))
    rate = _float((cost.get("prices") or {}).get("inr_per_usd")) or 1.0
    for role in [r for r in ROLES if r in (usage.get("models") or {})] + sorted(set(usage.get("models") or {}) - set(ROLES)):
        t = usage["models"][role]
        usd = _float((est.get("by_role_usd") or {}).get(role))
        cached = f", {100 * _int(t.get('cached_tokens')) // max(_int(t.get('prompt_tokens')), 1)} % cached" if _int(t.get("prompt_tokens")) else ""
        extra = f", {_int(t.get('unfinished'))} closed early (~{_int(t.get('unfinished_prompt_tokens'))} prompt tokens)" if _int(t.get("unfinished")) else ""
        unpriced = f", {_int(t.get('unpriced_calls'))} without a reported cost" if _int(t.get("unpriced_calls")) else ""
        out.append(f"  model {role}: {_int(t.get('calls'))} calls, {_int(t.get('prompt_tokens'))} prompt tokens{cached}, "
                   f"{_int(t.get('completion_tokens'))} completion ({_int(t.get('reasoning_tokens'))} reasoning){unpriced}{extra}: "
                   f"${usd:.4f} = Rs {usd * rate:.2f}")
    if _float(est.get("unfinished_streams_usd_upper")):
        usd = _float(est.get("unfinished_streams_usd_upper"))
        out.append(f"  streams closed before their end (upper bound): ${usd:.4f} = Rs {usd * rate:.2f}")
    stt_usd, tts_usd, agent_usd = _float(est.get("stt_usd")), _float(est.get("tts_usd")), _float(est.get("agent_usd"))
    speech = _float(usage.get("speech_seconds"))
    out.append(f"  speech-to-text ({usage.get('stt_provider') or 'sarvam'}): {_float(usage.get('stt_seconds')) / 60.0:.1f} min"
               + (f" ({speech / 60.0:.1f} min of it detected speech)" if speech else "") + f": ${stt_usd:.4f} = Rs {stt_usd * rate:.2f}")
    cache = usage.get("voice_cache") or {}
    out.append(f"  voice ({usage.get('tts_provider') or 'sarvam'}): {_int(usage.get('tts_characters'))} characters"
               + (f" (+{_int(cache.get('characters'))} played from the cache)" if _int(cache.get("hits")) else "")
               + f": ${tts_usd:.4f} = Rs {tts_usd * rate:.2f}")
    out.append(f"  agent room time: {minutes:.1f} min: ${agent_usd:.4f} = Rs {agent_usd * rate:.2f}")
    return out
