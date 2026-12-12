"""Messages pinned into the talker's conversation at a fixed place (audit C5, 2026-12-12).

A provider's prompt cache covers the longest byte-identical start of a request. The talker's request is [prefix, *history, state, note]:
the prefix never changes, the history only grows, the state is new every turn. Text that is the same for many turns but not for the
whole round (a problem's notes, the candidate's code once it stops changing) is pinned: put into the history once, at the point where it
was first needed, and left there byte for byte, so every later request has it inside the cached start.

The pins live beside the run's history, never inside it: the history is read by other code as candidate and interviewer turns only.
A pin's place is counted from the first message the run ever kept, so trimming the history in blocks (run.HISTORY_DROP) never moves a
pin against the messages around it; a pin whose place is trimmed away goes with it."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class Pin:
    at: int            # how many kept-or-trimmed history messages come before it
    key: str
    content: str


class PromptPins:
    def __init__(self) -> None:
        self.dropped = 0              # history messages trimmed away so far
        self.pins: list[Pin] = []

    def trimmed(self, count: int) -> None:
        """The history lost its `count` oldest messages: every pin placed inside them is gone too."""
        if count > 0:
            self.dropped += count
            self.pins = [p for p in self.pins if p.at >= self.dropped]

    def get(self, key: str) -> Pin | None:
        return next((p for p in reversed(self.pins) if p.key == key), None)

    def add(self, key: str, content: str, history_len: int) -> Pin:
        """Pin `content` after the history as it stands now (`history_len` messages kept)."""
        pin = Pin(self.dropped + history_len, key, content)
        self.pins.append(pin)
        return pin

    def drop(self, keep=lambda pin: False) -> int:
        """Remove every pin `keep` does not hold on to. Removing a pin changes the request from its place on, so the cached start ends
        there once: do it only when the pinned text is no longer true (another problem is current, the code has changed)."""
        before = len(self.pins)
        self.pins = [p for p in self.pins if keep(p)]
        return before - len(self.pins)

    def merge(self, history: list[dict[str, Any]], swap: dict[str, str] | None = None) -> list[dict[str, Any]]:
        """The history with each pin as a system message at its place. `swap` replaces a pin's text for this one request only (a turn that
        keeps the problem reads the notes without the hint ladder)."""
        if not self.pins:
            return history
        swap = swap or {}
        out: list[dict[str, Any]] = []
        pins = sorted(self.pins, key=lambda p: p.at)        # stable: pins at one place stay in the order they were added
        n = 0
        for i, message in enumerate(history):
            while n < len(pins) and pins[n].at - self.dropped <= i:
                out.append({"role": "system", "content": swap.get(pins[n].key, pins[n].content)})
                n += 1
            out.append(message)
        out += [{"role": "system", "content": swap.get(p.key, p.content)} for p in pins[n:]]
        return out
