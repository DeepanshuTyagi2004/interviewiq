"""What the interviewer has already said in this interview. A sentence that says the same thing again is held back
(talker.py's `repeat` rule); the same thing put differently is fine. Kept for the whole round, not a window of it.

A question also carries whether the candidate has answered it (the talker marks it, `mark_answered`). Once answered, its words may be used again later
in the round (the same follow-up on the next problem or story is a real question, not a repeat), and it no longer counts toward a loop: only questions
that went unanswered do (audit section 3, 2026-12-12)."""
from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Iterable

from app.interviewer.closing import announces_next_step
from app.interviewer.lines import LINES, LinePicker

MIN_WORDS = 4      # shorter sentences ("Right.", "Got it.", "Okay, go on.") are ordinary speech: saying them twice is natural
EXAMPLE_SIMILAR = 0.8   # similarity to a style example of the talker's prompt from which a sentence is that example said back
SIMILAR = 0.9      # word-level similarity from which a sentence is the same thing said again ("...your approach?" / "...your approach here?")
_WORD = re.compile(r"[a-z0-9]+")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
# What fills an empty turn when everything the talker said was held back: always a question, rotated so it never repeats back to back.
QUESTION_LINES = LINES["neutral:question"]     # the fill when the candidate's last turn asked something: never "How would you approach that?" at a question
NEUTRAL_LINES = LINES["neutral"]      # the pool (lines.py): drawn at random with no repeat in the round when the run gives a picker, else rotated
# The line that puts a problem up is the same every time on purpose ("Here's your second question. Give it a read, ..."): never a repeat.
REPEATABLE = re.compile(r"\bgive it a read\b|^here(?:['\u2019]s| is) your (?:first|second|third|fourth) question\b", re.IGNORECASE)


_STOP = frozenset("""about above after again also another because before being between could does doing each else ever from have here into just
    like make many more most much only other over same should some such than that their them then there these they this those through
    under very want what when where which while will with would your yours actually really still tell mean""".split())
GO_AHEAD_LINE = LINES["go_ahead"][0]
GO_AHEAD_GAP = 3         # turns between two "Sure, go ahead." fallbacks: in between, silence
LOOP_SHARED = 2          # content words two questions share for the later one to be the earlier one asked again
LOOP_AT = 2              # earlier UNANSWERED questions a new one must repeat (so it would be the third ask) before it is held back
# Rounds that are one long conversation about one system or one story: two different questions there share their nouns ("the cache service"), so
# the later one is the earlier one again only when three content words are shared (audit section 3, 2026-12-12).
LOOP_SHARED_OPEN = 3
OPEN_ROUNDS = frozenset({"system-design", "lld", "behavioural", "hiring-manager"})
REPEAT_RECENT_TURNS = 3  # an answered question said again in the same words within this many interviewer turns is still a repeat (it was just answered)


def _asked_something(text: str) -> bool:
    """Some sentence of the candidate's turn is a question (ends in "?")."""
    return any(x.rstrip("\"')\u201d ").endswith("?") for x in _SENTENCE_END.split((text or "").strip()) if x)


def _topic_words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]{5,}", text.lower()) if w not in _STOP}


def words_of(text: str) -> list[str]:
    return _WORD.findall(text.lower().replace("'", "").replace("’", ""))


def _example_words() -> list[tuple[str, list[str]]]:
    from app.interviewer.prompts import STYLE_EXAMPLES      # imported late: prompts reaches the conductor, which this module must not
    return [(x, w) for x, w in ((x, words_of(x)) for x in STYLE_EXAMPLES) if len(w) >= MIN_WORDS]


@dataclass
class Said:
    turn_id: str
    text: str
    words: list[str]
    question: bool = False
    answered: bool = False      # a question the candidate has answered since (an acknowledgement, a "don't know" or a question back is no answer)


class SaidTracker:
    def __init__(self) -> None:
        self._said: list[Said] = []
        self._neutral = 0
        self._neutral_q = 0
        self._go_ahead_at: int | None = None     # how many turns had been said when "Sure, go ahead." was last used
        self.lines: LinePicker | None = None     # the round's picker (the run sets it): the wordings of the fallback lines are drawn from it
        self.loop_shared = LOOP_SHARED           # content words two questions share to be one question (`for_round`)

    def for_round(self, round_type: str) -> None:
        """The loop rule of this round type: design, LLD, behavioural and hiring-manager rounds stay on one subject, so more must be shared."""
        self.loop_shared = LOOP_SHARED_OPEN if round_type in OPEN_ROUNDS else LOOP_SHARED

    def _recent_turns(self) -> set[str]:
        turns: list[str] = []
        for s in reversed(self._said):
            if s.turn_id not in turns:
                turns.append(s.turn_id)
                if len(turns) == REPEAT_RECENT_TURNS:
                    break
        return set(turns)

    def _still_a_repeat(self, earlier: Said, recent: set[str]) -> bool:
        """Whether a question said again in an earlier question's words repeats it: while that one went unanswered, or was said moments ago."""
        return not (earlier.question and earlier.answered) or earlier.turn_id in recent

    def repeat_of(self, text: str) -> str | None:
        """The earlier sentence this one says again, or None. A question whose earlier use was answered is a repeat only when that was moments ago
        (`REPEAT_RECENT_TURNS`): "And what does that cost in time?" is a real follow-up on the second problem too."""
        words = words_of(text)
        if len(words) < MIN_WORDS or REPEATABLE.search(text):
            return None
        asks = text.rstrip().endswith("?")
        recent = self._recent_turns() if asks else set()
        matcher = SequenceMatcher(None, autojunk=False)
        matcher.set_seq2(words)                      # the new sentence is the cached side: each earlier one is compared against it
        for example, example_words in _example_words():
            matcher.set_seq1(example_words)
            if matcher.ratio() >= EXAMPLE_SIMILAR:
                return example             # the prompt's own example, never to be said back
        for earlier in self._said:
            if asks and not self._still_a_repeat(earlier, recent):
                continue
            if earlier.words == words:
                return earlier.text
            matcher.set_seq1(earlier.words)
            if matcher.real_quick_ratio() >= SIMILAR and matcher.quick_ratio() >= SIMILAR and matcher.ratio() >= SIMILAR:
                return earlier.text
        return None

    def has(self, pattern: "re.Pattern[str]") -> bool:
        """Whether anything already said in this interview matches (a line that is said once in a round: "take your time")."""
        return any(pattern.search(s.text) for s in self._said)

    def text(self) -> str:
        """Everything said so far, for asking whether a topic has come up in the round."""
        return " ".join(s.text for s in self._said)

    def question_loop(self, text: str, last: int = 6) -> list[str]:
        """The earlier questions (of the last few) that went unanswered and that this question asks again in other words: a third ask of the same
        thing is a loop. A question they answered is not counted: going deeper on a thread after good answers is not a loop."""
        if not text.rstrip().endswith("?") or len(words_of(text)) < 5:
            return []
        mine = _topic_words(text)
        asked = [s for s in self._said if s.question][-last:]
        return [s.text for s in asked if not s.answered and len(mine & _topic_words(s.text)) >= self.loop_shared]

    def open_question(self, skip_turn: str = "") -> str:
        """The last question said (in a turn other than `skip_turn`) that nobody has answered yet, or ""."""
        return next((s.text for s in reversed(self._said) if s.question and s.turn_id != skip_turn and not s.answered), "")

    def mark_answered(self, skip_turn: str = "") -> None:
        """The candidate answered what was last asked: the questions of that turn are answered, and so is any earlier unanswered one that asked the
        same thing (it was that question put before). Questions of `skip_turn` (the turn being spoken now) are never marked."""
        last = next((s.turn_id for s in reversed(self._said) if s.question and s.turn_id != skip_turn), None)
        if last is None:
            return
        topics = [_topic_words(s.text) for s in self._said if s.question and s.turn_id == last]
        for s in self._said:
            if s.question and not s.answered and s.turn_id != skip_turn and (
                    s.turn_id == last or any(len(t & _topic_words(s.text)) >= LOOP_SHARED for t in topics)):
                s.answered = True

    def add(self, text: str, turn_id: str, answered: bool = False) -> None:
        words = words_of(text)
        if len(words) >= MIN_WORDS and not REPEATABLE.search(text):
            self._said.append(Said(turn_id, text, words, question=text.rstrip().endswith("?"), answered=answered))

    def forget(self, turn_id: str) -> None:
        """An interrupted turn: the candidate may not have heard it to the end, so it may be said again."""
        self._said = [s for s in self._said if s.turn_id != turn_id]

    def keep_only(self, turn_id: str, heard: str) -> None:
        """The voice was cut off: of this turn only what was played counts as said (the rest may be said again). A live round
        held back "does that sound good to you?" as a repeat when the candidate had only heard "It's a forty-five minute"."""
        self.forget(turn_id)
        for sentence in _SENTENCE_END.split(heard or ""):
            self.add(sentence, turn_id)

    def seed(self, texts: Iterable[str]) -> None:
        """A resumed interview: what the stored conversation already said. Its questions count as answered (the conversation went on after them; the
        conductor's own checkpointed record still holds a question asked as often as it may be), except the very last one, which may still be open."""
        for text in texts:
            for sentence in _SENTENCE_END.split(text):
                self.add(sentence, "restored", answered=True)
        if self._said and self._said[-1].question:
            self._said[-1].answered = False

    def _open_once(self, question: str) -> bool:
        """The question was asked exactly once so far and nobody answered it: asking it a second time is allowed (never a third)."""
        same = [s for s in self._said if s.question and s.text == question]
        return len(same) == 1 and not same[0].answered

    def neutral(self, candidate_text: str = "", open_asks: Iterable[str] = ()) -> str | None:
        """What fills an empty turn. When they have just said what they will do next ("let me trace it"), "Sure, go ahead." once every few
        turns and silence in between (a request for more would be a non sequitur); otherwise the rotating question.

        `open_asks`: the earlier questions this turn tried to ask again and was held back for (the `repeat` rule's matches). One that is still
        open (asked once, never answered) is the real follow-up here, and it is said in place of a neutral line: "Could you say a bit more about
        that?" after a question they never answered loses the thread (audit section 3, 2026-12-12). Never when they asked something themselves."""
        if announces_next_step(candidate_text):
            turns = len({s.turn_id for s in self._said})
            if self._go_ahead_at is not None and turns - self._go_ahead_at < GO_AHEAD_GAP:
                return None
            self._go_ahead_at = turns
            return self.lines.pick("go_ahead") if self.lines is not None else GO_AHEAD_LINE
        if _asked_something(candidate_text):
            # They asked a question and every sentence of the reply was held back: a prompt for MORE from them is a non sequitur (3e574171: "How would
            # you approach that?" four times after their questions), so ask them to put it once more. Same no-repeat rule as the neutral pool.
            if self.lines is not None:
                return self.lines.pick("neutral:question")
            line = QUESTION_LINES[self._neutral_q % len(QUESTION_LINES)]
            self._neutral_q += 1
            return line
        for question in reversed(list(open_asks)):
            if self._open_once(question):
                return question
        if self.lines is not None:
            return self.lines.pick("neutral")
        line = NEUTRAL_LINES[self._neutral % len(NEUTRAL_LINES)]
        self._neutral += 1
        return line
