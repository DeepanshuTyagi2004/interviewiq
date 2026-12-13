"""The director (spec §5.2): a background LLM that reads the whole interview every few turns and writes
a structured brief. Single flight: triggers that arrive while a run is in progress merge into the
next run. It never speaks; failures are logged and the talker keeps the last brief."""
from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Awaitable, Callable

from pydantic import ValidationError

from app.interviewer.brief import BRIEF_SCHEMA, Brief
from app.interviewer.closing import is_acknowledgement
from app.interviewer.llm import LLMBillingError
from app.interviewer.predicates import content_words

logger = logging.getLogger(__name__)

# Reasons that are a real change of state and never wait for the gap; the rest (a candidate's turn, keystrokes, a hold, a proctor event) are coalesced.
URGENT_REASONS = frozenset({"item", "flow", "conduct", "time", "stale", "set_aside"})
# The least time between the starts of two runs (03bc5a6f: ~55 runs in 13 min, 4-6 s apart with near-identical briefs, workspace keystrokes included).
MIN_GAP_S = 12.0
WORKSPACE_GAP_S = 25.0       # a run woken only by the workspace (code or board edits) waits longer


# Reasons whose run is never filtered by `worth_running` (a real change of state), and the ones a failed run asks for again once.
RETRY_REASONS = frozenset({"item", "flow", "conduct"})
# A run that only the workspace or a candidate turn asked for waits for something worth reading, but never longer than this since the last run started
# (03bc5a6f: 55 runs in 13 min; triggers were turns 25, workspace 17, both 5, and the 12 s gap alone cut only 35-40 % of them; the workspace-only
# briefs repeated the one before: same goal, same move).
STALE_RUN_S = 60.0
# The brief's output cap when the caller gives none (the worker passes INTERVIEWER_DIRECTOR_MAX_TOKENS). It was the client's default 3000; stored
# replies are 424-1210 tokens with reasoning "low" (audit 2026-12-12, C2). A reply cut by the cap is lost, so this keeps headroom.
DEFAULT_MAX_TOKENS = 2000
# After this many failures in a row the director waits before the next run instead of re-hitting the API on every trigger: base, doubling, capped.
BACKOFF_AFTER = 2
BACKOFF_BASE_S = 30.0
BACKOFF_CAP_S = 240.0


def turn_carries_content(text: str, placed: str | None = None) -> bool:
    """Whether a candidate turn is worth a director run: not a bare acknowledgement or sound ("Hmm", "okay", "uh") and not words placed as thinking
    aloud or reading the problem (the addressed check's label). A question always counts. A short real answer ("binary search") counts."""
    if placed in ("thinking_aloud", "reading_problem"):
        return False
    t = (text or "").strip()
    if "?" in t:
        return True
    return bool(content_words(t)) and not is_acknowledgement(t)


# A code change is worth a run when this many lines differ from what the last brief saw, or this many characters: one keystroke or a renamed variable
# is not (03bc5a6f: 17 workspace-only runs, most of them at 25 s spacing while the candidate typed one function). Board summaries always count.
CODE_CHANGE_LINES = 3
CODE_CHANGE_CHARS = 120


def code_changed_meaningfully(seen: str, now: str) -> bool:
    """The code differs enough from what the last brief saw: CODE_CHANGE_LINES different lines (a set difference, not an edit script) or a length
    change of CODE_CHANGE_CHARS. Never raises; two equal texts are no change."""
    if seen == now:
        return False
    a, b = (seen or "").splitlines(), (now or "").splitlines()
    return len(set(a) ^ set(b)) >= CODE_CHANGE_LINES or abs(len(now or "") - len(seen or "")) >= CODE_CHANGE_CHARS


def default_gap(reasons: set[str]) -> float:
    """Seconds that must pass after the last run started before one for these reasons may start."""
    if reasons & URGENT_REASONS:
        return 0.0
    return WORKSPACE_GAP_S if reasons <= {"workspace"} else MIN_GAP_S


class Director:
    def __init__(self, chat, build_messages: Callable[[], Awaitable[list[dict[str, Any]]]],
                 on_brief: Callable[[Brief, dict[str, Any]], Awaitable[None]],
                 on_failure: Callable[[str], Awaitable[None]] | None = None,
                 gap_for: Callable[[set[str]], float] | None = None, stamp: Callable[[], Any] | None = None,
                 worth_running: Callable[[set[str]], bool] | None = None, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], Awaitable[None]] = asyncio.sleep, max_tokens: int | None = None) -> None:
        self.chat = chat
        self.max_tokens = int(max_tokens) if max_tokens else DEFAULT_MAX_TOKENS
        self.dropped_wakes = 0              # keystroke-only wakes dropped at the staleness limit (see _pace)
        self.build_messages = build_messages
        self.on_brief = on_brief
        self.on_failure = on_failure
        self.gap_for = gap_for              # None: no pacing at all (tests): no gap, no worth check, no back-off; the run passes `default_gap`
        self.worth_running = worth_running  # non-urgent reasons run only when this says something worth reading changed (or STALE_RUN_S passed)
        self.stamp = stamp                  # called as a run's request is built; its value goes to on_brief's meta ("stamp"): what the conversation looked like to this brief
        self._clock, self._sleep = clock, sleep
        self._last_started: float | None = None
        self._backoff_until = 0.0
        self._retried: set[str] = set()
        self._pending: set[str] = set()
        self._task: asyncio.Task | None = None
        self.runs = 0
        self.failures = 0
        self.consecutive_failures = 0
        self.last_error: BaseException | None = None

    def trigger(self, reasons: set[str]) -> None:
        if not reasons:
            return
        self._pending |= set(reasons)
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._loop())

    async def _pace(self) -> None:
        """Wait until a run may start: the gap since the last run, any back-off, and (for a run woken only by turns and the workspace) something
        worth reading. Triggers that arrive meanwhile merge in (never two runs at once: this loop is the only runner)."""
        while True:
            now, reasons = self._clock(), self._pending
            wait = max(self._backoff_until - now, 0.0)
            if self._last_started is not None:
                wait = max(wait, self._last_started + self.gap_for(reasons) - now)
            if wait > 0:
                await self._sleep(min(wait, 1.0))
                continue
            if (self.worth_running is not None and self._last_started is not None and not reasons & URGENT_REASONS
                    and not self.worth_running(reasons)):
                if now - self._last_started < STALE_RUN_S:
                    await self._sleep(1.0)
                    continue
                if reasons <= {"workspace"}:
                    # Keystrokes alone never buy a run (audit 2026-12-12, C2): the staleness limit used to let a wake that only the workspace asked
                    # for run after 60 s although the code had not changed in any way worth reading. It is dropped; the next edit asks again and is
                    # measured against the code the last brief read, so small edits add up. A candidate turn still runs at the limit.
                    self._pending -= {"workspace"}
                    self.dropped_wakes += 1
                    return
            return

    async def _loop(self) -> None:
        while self._pending:
            if self.gap_for is not None:
                await self._pace()
                if not self._pending:
                    break                   # the only reason was dropped (a keystroke-only wake with nothing worth reading)
            reasons, self._pending = self._pending, set()
            started = time.perf_counter()
            self._last_started = self._clock()
            # Stamped as the request is built, not when the run was asked for: the pacing can hold a run for seconds, and the request then holds every
            # turn spoken meanwhile. Dating it from the ask called a brief that had seen everything late and dropped it (audit section 3, 2026-12-12).
            # Taken before the build (which may wait on a board snapshot), so a turn that lands during the build can only make the brief look older.
            stamp = self.stamp() if self.stamp is not None else None
            try:
                messages = await self.build_messages()
                data, usage = await self.chat.json(messages, "brief", BRIEF_SCHEMA, self.max_tokens)
                brief = Brief.model_validate(data)
            except (ValidationError, Exception) as exc:  # noqa: BLE001 - never let a brief failure end the round
                await self._failed(exc, reasons)
                continue
            self.runs += 1
            self.consecutive_failures, self._retried, self.last_error = 0, set(), None
            try:
                await self.on_brief(brief, {"triggers": sorted(reasons), "usage": usage, "stamp": stamp,
                                            "latency_ms": int((time.perf_counter() - started) * 1000)})
            except Exception as exc:  # noqa: BLE001 - a callback that raises must not kill the loop: the next trigger still runs
                logger.exception("director brief callback failed: %s", exc)

    async def _failed(self, exc: BaseException, reasons: set[str]) -> None:
        self.failures += 1
        self.consecutive_failures += 1
        self.last_error = exc
        logger.warning("director run failed: %s", exc)
        if self.on_failure is not None:
            try:
                await self.on_failure(f"{type(exc).__name__}: {exc}")
            except Exception as cb:  # noqa: BLE001
                logger.exception("director failure callback failed: %s", cb)
        # A real change of state (a move, a flow step, a conduct finding) is asked again once, so a blip does not lose it (audit 2026-12-10).
        again = (reasons & RETRY_REASONS) - self._retried
        if again:
            self._retried |= again
            self._pending |= again
        if isinstance(exc, LLMBillingError):
            self._backoff_until = self._clock() + BACKOFF_CAP_S          # the key is refused or empty: retrying every trigger only repeats it
        elif self.consecutive_failures >= BACKOFF_AFTER:
            self._backoff_until = self._clock() + min(BACKOFF_CAP_S, BACKOFF_BASE_S * 2 ** (self.consecutive_failures - BACKOFF_AFTER))

    async def idle(self) -> None:
        while self._task is not None and not self._task.done():
            await self._task

    async def aclose(self) -> None:
        if self._task is not None and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
