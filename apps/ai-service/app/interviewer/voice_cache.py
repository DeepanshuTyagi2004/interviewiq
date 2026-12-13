"""Fixed wordings synthesised once per voice and replayed from a cache on disk (audit 2026-12-12, C4; INTERVIEWER_VOICE_CACHE, default off).

What it covers. The interviewer's fixed vocabulary only: the wordings of `lines.LINES`, the default fillers, the persona's own fillers,
acknowledgements and nods from the blueprint, and the two technical-ending lines. Nothing the model wrote and nothing about the candidate is
ever written to disk: a text that is not on the list is never cached.

How a line gets in. The first time a listed line is needed and is not cached, it is spoken through the voice as always and, in the
background, rendered once more through the voice's one-shot `synthesize` and saved (one extra paid synthesis of that line, once per voice per
cache directory). From then on it is played from the cache.

The key is the provider, model, voice, pace, sample rate and the text, so a changed voice or pace never plays another's audio.

Every method here is safe to call on the speech path: a miss, a corrupt file, a full disk or a voice error returns "not cached" and the
caller synthesises the line the normal way. Nothing here may stop a line from being spoken."""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import tempfile
from pathlib import Path
from typing import Any, AsyncIterator, Callable, Iterable

from app.interviewer import fillers
from app.interviewer.lines import LINES, habits_of

logger = logging.getLogger(__name__)

CACHE_VERSION = "vc1"
MAX_LINE_CHARS = 200          # a fixed line longer than this is not cached
MAX_AUDIO_SECONDS = 30.0      # a rendering longer than this is not believed
FRAME_MS = 100                # cached audio is handed back in frames of this length
MAX_FAILURES = 2              # a line that failed to render this often is left to normal synthesis for the rest of the process


def cacheable_lines(blueprint: dict[str, Any] | None, extra: Iterable[str] = ()) -> frozenset[str]:
    """The fixed vocabulary of a round: every wording the code can say verbatim. Never raises; a blueprint it cannot read adds nothing."""
    out: set[str] = set()

    def add(text: Any) -> None:
        text = str(text or "").strip()
        if text and len(text) <= MAX_LINE_CHARS and "{" not in text:
            out.add(text)

    for pool in LINES.values():
        for wording in pool:
            add(wording)
    for stage in fillers.STAGES:
        for wording in stage:
            add(wording)
    for wording in (*fillers.RECOVERY_SHORT, *fillers.RECOVERY_APOLOGY, *extra):
        add(wording)
    try:
        habits = habits_of(blueprint) or {}
        for key in ("acks", "backchannels"):
            for wording in habits.get(key) or ():
                add(wording)
        for pool in (habits.get("fillers") or {}).values():
            for wording in pool or ():
                add(wording)
    except Exception:  # noqa: BLE001 - an odd blueprint just has no persona phrases in the cache
        logger.debug("could not read the persona's phrases for the voice cache", exc_info=True)
    return frozenset(out)


def default_directory() -> Path:
    return Path(tempfile.gettempdir()) / "interviewiq-voice-cache"


def _livekit_frame(data: bytes, sample_rate: int, num_channels: int) -> Any:
    from livekit import rtc      # imported late: tests use a fake frame
    return rtc.AudioFrame(data=data, sample_rate=sample_rate, num_channels=num_channels,
                          samples_per_channel=len(data) // (2 * num_channels))


class VoiceCache:
    """`get(text)` is the cached audio as frames or None; `want(text)` renders a listed line in the background once."""

    def __init__(self, directory: str | os.PathLike[str] | None, *, identity: Iterable[Any], allowed: Iterable[str],
                 synthesize: Callable[[str], Any], meter: Any = None, make_frame: Callable[[bytes, int, int], Any] = _livekit_frame) -> None:
        self.directory = Path(directory) if directory else default_directory()
        self.identity = "|".join(str(part) for part in (CACHE_VERSION, *identity))
        self.allowed = frozenset(allowed)
        self._synthesize = synthesize          # text -> an async iterable of events with `.frame` (livekit `tts.synthesize`)
        self._meter = meter
        self._make_frame = make_frame
        self._memory: dict[str, tuple[bytes, int, int]] = {}
        self._rendering: dict[str, asyncio.Task] = {}
        self._failures: dict[str, int] = {}

    # --- lookups (synchronous, never raise) ---

    def is_listed(self, text: str) -> bool:
        return isinstance(text, str) and text.strip() in self.allowed

    def key(self, text: str) -> str:
        return hashlib.sha256((self.identity + "|" + text.strip()).encode("utf-8")).hexdigest()

    def _path(self, text: str) -> Path:
        return self.directory / (self.key(text) + ".pcm")

    def _load(self, text: str) -> tuple[bytes, int, int] | None:
        text = text.strip()
        if text in self._memory:
            return self._memory[text]
        raw = self._path(text).read_bytes()
        header, _, pcm = raw.partition(b"\n")
        meta = json.loads(header)
        rate, channels = int(meta["sample_rate"]), int(meta["num_channels"])
        if meta.get("text") != text or rate <= 0 or channels <= 0 or not pcm or len(pcm) % (2 * channels):
            raise ValueError("not this line's audio")
        self._memory[text] = (pcm, rate, channels)
        return self._memory[text]

    def get(self, text: str) -> list[Any] | None:
        """The line's audio as frames, or None when it is not listed, not cached yet, or unreadable. A hit is counted on the cost meter."""
        try:
            if not self.is_listed(text):
                return None
            try:
                pcm, rate, channels = self._load(text)
            except FileNotFoundError:
                return None
            step = max(1, rate * FRAME_MS // 1000) * 2 * channels
            frames = [self._make_frame(pcm[i:i + step], rate, channels) for i in range(0, len(pcm), step)]
            if not frames:
                return None
            if self._meter is not None:
                self._meter.on_cached_line(text.strip())
            return frames
        except Exception as exc:  # noqa: BLE001 - a bad file is a miss, and is not tried again as it stands
            logger.warning("voice cache: could not read a cached line (%s); it will be synthesised", exc)
            self._forget(text)
            return None

    def _forget(self, text: str) -> None:
        try:
            self._memory.pop(text.strip(), None)
            self._path(text).unlink(missing_ok=True)
        except Exception:  # noqa: BLE001
            pass

    async def frames(self, frames: list[Any]) -> AsyncIterator[Any]:
        """The frames as the async stream `AgentSession.say(audio=...)` takes."""
        for frame in frames:
            yield frame

    # --- filling (background, never raises into the caller) ---

    def want(self, text: str) -> None:
        """Render a listed line that is not cached yet, in the background. Does nothing for an unlisted line, one already cached or rendering,
        or one that keeps failing. Must be called from the event loop; outside one it does nothing."""
        try:
            text = (text or "").strip()
            if not self.is_listed(text) or text in self._memory or text in self._rendering or self._failures.get(text, 0) >= MAX_FAILURES:
                return
            if self._path(text).exists():
                return
            task = asyncio.get_running_loop().create_task(self.render(text))
            self._rendering[text] = task
            task.add_done_callback(lambda _t, key=text: self._rendering.pop(key, None))
        except Exception:  # noqa: BLE001 - no loop, no directory: the line is simply synthesised each time
            logger.debug("voice cache: could not schedule a rendering", exc_info=True)

    async def render(self, text: str) -> bool:
        """Synthesise one listed line and save it. True when it was saved."""
        text = (text or "").strip()
        if not self.is_listed(text):
            return False
        try:
            chunks: list[bytes] = []
            rate = channels = 0
            stream = self._synthesize(text)
            try:
                async for event in stream:
                    frame = getattr(event, "frame", event)
                    data = frame.data
                    chunks.append(data.tobytes() if hasattr(data, "tobytes") else bytes(data))
                    rate, channels = int(frame.sample_rate), int(frame.num_channels)
            finally:
                close = getattr(stream, "aclose", None)
                if close is not None:
                    await close()
            pcm = b"".join(chunks)
            if not pcm or rate <= 0 or channels <= 0 or len(pcm) % (2 * channels):
                raise ValueError("the voice returned no usable audio")
            if len(pcm) / (2 * channels * rate) > MAX_AUDIO_SECONDS:
                raise ValueError("the rendering is implausibly long")
            header = json.dumps({"version": CACHE_VERSION, "text": text, "sample_rate": rate, "num_channels": channels}).encode("utf-8")
            self.directory.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=self.directory, suffix=".tmp")
            try:
                with os.fdopen(fd, "wb") as handle:
                    handle.write(header + b"\n" + pcm)
                os.replace(tmp, self._path(text))
            except BaseException:
                Path(tmp).unlink(missing_ok=True)
                raise
            self._memory[text] = (pcm, rate, channels)
            return True
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - the line stays uncached and is synthesised as before
            self._failures[text] = self._failures.get(text, 0) + 1
            logger.warning("voice cache: could not render %r (%s)", text[:40], exc)
            return False

    def cancel(self) -> None:
        for task in list(self._rendering.values()):
            task.cancel()
