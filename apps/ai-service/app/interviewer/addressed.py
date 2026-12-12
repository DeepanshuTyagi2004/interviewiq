"""Is the candidate talking to the interviewer? (decided 2026-10-19; spec "Addressed to the interviewer")

A candidate who thinks aloud or reads the problem aloud is not asking anything, and a reply to that interrupts them. The rules here place most
utterances without a model call; what they cannot place is left (`None`) for the model, and `lean` is the fallback when it is not asked or fails.
`AddressedState` is what the run remembers across a round (check-ins, the nudge timer, the interviewer's last question and whether it was answered, a
question that was met with silence and is still owed); it round-trips through the checkpoint.

Audit 2026-12-12 (section 2, "why it confuses thinking aloud with talking to it"): an answer counts as one only inside an answer window (`answer_window`),
the coding-round self-talk rules need a workspace in use, the self-talk openers are fillers and fragments only, a Hindi ask goes to the model, and a failed
check stays silent while code is changing and replies otherwise. `AddressedTuning` holds the numbers that are judgement calls (settings, app/config.py)."""
from __future__ import annotations

import asyncio
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Literal

from app.interviewer.predicates import echo_stems
from app.interviewer.closing import (asks_for_constraints, asks_for_format, asks_for_help, asks_for_hint, asks_to_change_problem, asks_to_explain,
                                     awaiting_answer, trails_off)

logger = logging.getLogger(__name__)

Addressed = Literal["to_interviewer", "thinking_aloud", "reading_problem", "unclear"]
ADDRESSED_VALUES = ("to_interviewer", "thinking_aloud", "reading_problem", "unclear")
ADDRESSED_PROMPT_VERSION = "a2"
ADDRESSED_TIMEOUT_S = 1.2      # one budget for the one call (it was 0.8 s at the end of the turn and 1.2 s for the early check; setting ADDRESSED_TIMEOUT_SECONDS)
ADDRESSED_THRESHOLD = 0.6
ADDRESSED_MAX_TOKENS = 40
ADDRESSED_TEMPERATURE = 0.0

# The first seconds after a problem goes up lean to "reading it aloud".
READING_LEAN_S = 60.0
NUDGE_AFTER_S = 10.0     # after a check-in, a silence this long gets one nudge, never a second (and never a reply: silence is not a question)
ASK_ARMED_S = 15.0       # the Ask interviewer button counts for the next words said within this long
# The answer window (audit 2026-12-12): words count as the answer to the interviewer's question only this soon after it (or after their first answer to it),
# or as the first thing said after it within the longer bound, or when they share content words with it. Before, anything said after a line ending in "?"
# was an answer, however long ago it was asked and however often it had been answered.
ANSWER_WINDOW_S = 20.0
ANSWER_FIRST_TURN_S = 60.0
CHECKIN_EVERY_S = 180.0  # the check-in may be asked again on the same problem after this long (it was once per problem); 0 = once per problem
SILENCED_ASK_QUIET_S = 6.0   # a question-shaped turn met with silence is answered after this much quiet (no speech, no typing); 0 = only when they repeat it
SILENCED_ASK_MAX_S = 45.0    # ... and is forgotten this long after it was said
EARLY_DEBOUNCE_S = 0.3       # the early model check waits this long for another final segment before it is sent (the worker's value; a run's default is 0)


@dataclass(frozen=True)
class AddressedTuning:
    """The numbers of the addressed check that are judgement calls, from settings (`from_settings`). The defaults are the decided values, except the
    debounce: a run built without settings (tests, simulations, scripts) never sleeps for real seconds, so it is 0 there and the worker passes the setting."""
    answer_window_s: float = ANSWER_WINDOW_S
    answer_first_turn_s: float = ANSWER_FIRST_TURN_S
    timeout_s: float = ADDRESSED_TIMEOUT_S
    checkin_every_s: float = CHECKIN_EVERY_S
    silenced_ask_quiet_s: float = SILENCED_ASK_QUIET_S
    early_debounce_s: float = 0.0

    @classmethod
    def from_settings(cls, settings: Any) -> "AddressedTuning":
        return cls(answer_window_s=settings.addressed_answer_window_seconds, answer_first_turn_s=settings.addressed_answer_first_turn_seconds,
                   timeout_s=settings.addressed_timeout_seconds, checkin_every_s=settings.addressed_checkin_every_seconds,
                   silenced_ask_quiet_s=settings.addressed_silenced_ask_quiet_seconds, early_debounce_s=settings.addressed_early_debounce_seconds)

QUICK_QUESTION = re.compile(r"\bquick question\b", re.I)
DIRECT_REQUEST = re.compile(
    r"\b(?:can you|could you|would you|is it (?:ok|okay|fine|alright) if|should i|sorry|excuse me|do you mean|are we allowed|am i allowed)\b", re.I)
# Self-talk by its opening words (audit 2026-12-12: narrowed). A thinking noise or "wait / let me think" opens self-talk whatever follows. The other openers
# ("okay so", "so if", "maybe I", "I'll", "I think I") also open an explanation to the interviewer ("okay so my approach is to use a hash map"), so they count
# only on a fragment: words that trail off, or an "if" with no "then". A whole sentence behind such an opener is left to the model.
SELF_TALK = re.compile(r"^\s*(?:hmm+|mm+|umm?|uh+|er+|wait|let me think|let me see)\b", re.I)
_FRAGMENT_OPENER = re.compile(r"^\s*(?:(?:okay|ok)[,\s]+so|so[,\s]+if|if|so[,\s]+maybe|maybe i|i'll|i will|i think i)\b", re.I)
_OPEN_IF = re.compile(r"^\s*(?:(?:okay|ok|so|and|but)\b[,\s]*)*if\b(?!.*\b(?:then|i(?:'ll| will| can| would| should)|we (?:can|will|should))\b)(?!.*,\s*\w+\s+\w+)", re.I)
_THINKING_REPLY = re.compile(
    r"\b(?:no|nope|just thinking|thinking|working (?:it|through)|myself|not (?:for|to) you|out loud|carry on|keep going)\b", re.I)
_DIRECT_NO_SORRY = re.compile(r"\b(?:can you|could you|would you|do you mean|are we allowed|am i allowed)\b", re.I)
_WH_ANYWHERE = re.compile(r"\b(?:what (?:does|do|is|are|if|about|happens)|how (?:do|does|can|should|many|much)|why|which|i mean)\b", re.I)
_NOT_FOR_YOU = re.compile(r"\bnot (?:for|to) you\b", re.I)
_FOR_YOU = re.compile(r"\b(?:for|to) (?:you|me)\b", re.I)
_INTERROGATIVE_START = re.compile(
    r"^\s*(?:(?:so|and|okay|ok|um+|uh+|well)\b[,\s]*)*(?:what|how|why|does|do|is|are|can|could|should|will|would|which|where|when)\b", re.I)
_YES_START = re.compile(r"^\s*(?:yes|yeah|yep)\b", re.I)


_FILLER = re.compile(
    r"^\s*(?:(?:hmm+|umm?|uh+|er+|ah+|oh|so|and|okay|ok|well|wait|also|actually|then|but|no|nope|yeah|yes|sorry|like|now|right|i mean|i was wondering|"
    r"i wanted to ask|just)\b[,\s]*)+", re.I)
# Words that are only a thinking noise or a pause-filler: said alone they ask nothing ("Hmm", "Hmm hmm hmm", "Okay"). "yes", "no", "sorry" are left out on
# purpose: those can answer the interviewer.
_FILLER_ONLY = re.compile(r"^(?:\s*(?:hmm+|mm+|mhm+|umm?|uh+|er+|ah+|oh|ok(?:ay)?|so|well|right|alright|let me think|let me see)\b[\s,.!\u2026-]*)+$", re.I)
_YES_NO_START = re.compile(r"^(?:does|do|is|are|can|could|should|will|would|am|may|shall|did)\b", re.I)
_WH_START = re.compile(r"^(?:what|how|why|which|where|when|who)\b", re.I)
# A question in the middle of a sentence ("I think I will use dp, is that fine", "so can I use extra space"), or a closing tag question.
_ASK_ANYWHERE = re.compile(
    r"\b(?:(?:can|could|may|should|shall|do|does|am) (?:i|we)\b|(?:can|could) (?:the|it|n|there|this|that|a|an)\b|(?:is|are) (?:it|that|this|there|we) (?:ok|okay|fine|alright|allowed|possible|right|correct|enough|good)\b|"
    r"(?:is|are) (?:there|it|we)\b|is that (?:fine|ok|okay|right|correct|alright)|"
    r"what(?:'s| is| are) the (?:format|time limit|space limit|limits?|input|output|inputs|outputs|size|range|expected)|does that (?:make sense|work)|makes sense\?|doubts?|questions?)\b|(?:\bright|\bcorrect)\s*[?.!]*\s*$", re.I)
# A wh-question or "tell me" inside a read-out ("given a string of digits what does zero decode to"): the read-out stops being only a read-out.
_ASK_IN_READOUT = re.compile(r"\b(?:what (?:does|do|is|are|if|about|happens)|tell me|give me|show me|i mean)\b", re.I)
# The interviewer invites the candidate to ask ("let me know if...", "just say"): from then on only a specific ask is answered on that item (direct-only).
INVITES = re.compile(
    r"\b(?:let me know|tell me if|say if you|just say|feel free to (?:ask|say|tell)|if you'd like (?:me|to ask)|when you(?:'re| are) ready|"
    r"whenever you(?:'re| are)? ready|whenever you want me|i'm here if you need|ask me (?:if|anything|whenever))", re.I)
_CLAUSE_SPLIT = re.compile(r"[,.;:!?\-]+")
_HELP_WORD = re.compile(r"\bhelp\b", re.I)
_STUCK = re.compile(r"\b(?:stuck|lost|confused|no idea|not sure|don'?t (?:know|understand|get)|do not (?:know|understand))\b", re.I)


def is_self_talk(text: str) -> bool:
    """Self-talk by its shape alone: a thinking noise or "wait / let me think" at the start, or a fragment behind "okay so / so if / maybe I / I'll" (it trails
    off, or its "if" has no "then"). "Okay so my approach is to use a hash map" is a whole sentence told to the interviewer: not placed here."""
    t = text or ""
    if SELF_TALK.search(t):
        return True
    return bool(_FRAGMENT_OPENER.search(t)) and (trails_off(t) or bool(_OPEN_IF.search(t)))


def _clauses(text: str) -> list[str]:
    return [c for c in (_FILLER.sub("", x).strip() for x in _CLAUSE_SPLIT.split(text or "")) if c]


def is_strong_request(text: str, *, reveal: bool = True) -> bool:
    """A plain ask of the interviewer, by the shared detectors (hint, a different problem, constraints, an explanation, the format) or a direct
    "can you / sorry / should I", stuck or help: for the interviewer without asking a model. (asks_for_help is too broad for this: it matches "done" and any "?".)
    `reveal=False` leaves out the asks a read-out of the problem trips ("constraints", "explain"): a candidate reading the statement aloud is not asking."""
    t = text or ""
    if DIRECT_REQUEST.search(t) or asks_for_hint(t) or asks_to_change_problem(t) or _STUCK.search(t) or _HELP_WORD.search(t):
        return True
    return reveal and bool(asks_for_constraints(t) or asks_to_explain(t) or asks_for_format(t))


def is_ask_cue(text: str) -> bool:
    """A yes/no question or a closing "is that fine / right", anywhere in the words, with or without a question mark (speech-to-text drops it)."""
    t = text or ""
    return bool(_ASK_ANYWHERE.search(t) or any(_YES_NO_START.match(c) for c in _clauses(t)))


def has_question_cue(text: str) -> bool:
    """Any sign the words may be a question or a request: a question mark, a request, a yes/no ask or a wh-word opening any clause."""
    t = text or ""
    return "?" in t or asks_for_help(t) or is_strong_request(t) or is_ask_cue(t) or any(_WH_START.match(c) for c in _clauses(t))


_DIRECT_ASK_WORDS = re.compile(
    r"\b(?:please|repeat|again|one more time|explain|i want to|i'd like to|i would like to|i'd prefer|i would prefer|"
    r"(?:do not|don't|didn't|did not) (?:get|understand))\b", re.I)


def has_direct_ask_cue(text: str) -> bool:
    """The cue for a specific ask on an item where the interviewer invited questions: any question cue, plus a polite or plain request
    ("repeat that please", "explain example two", "I'd prefer java", "I do not get it")."""
    return has_question_cue(text) or bool(_DIRECT_ASK_WORDS.search(text or ""))


def is_invite(text: str) -> bool:
    """An interviewer line that invites the candidate to ask (one regex search)."""
    return bool(INVITES.search(text or ""))


def asks_inside_readout(text: str) -> bool:
    """An ask anywhere in words that overlap the problem: a yes/no ask, a question mark, a wh-clause opening any clause, "what does ...", "tell me / give me ...".
    A pure read-out has none of these. (The constraints detector is left out on purpose: a statement that says "constraints" is not an ask.)"""
    t = text or ""
    return bool(is_ask_cue(t) or "?" in t or any(_WH_START.match(c) for c in _clauses(t)) or _ASK_IN_READOUT.search(t))


# Romanised-Hindi talk (audit 2026-12-10, 03bc5a6f seq 25, 79-80): a candidate who thinks aloud in Hindi-English ("Theek hai, toh kya batana hai ismein?")
# was answered because anything after an interviewer question counted as an answer. A HEURISTIC, deliberately a small word list: function words and very common
# verbs only, and never a word that is also ordinary English ("to", "do", "me", "main", "so", "the", "hi"). A short list under-matches rather than over-matches;
# a miss falls through to the old rules, so it can only add silence for talk that is mostly Hindi and addresses nobody.
HINDI_WORDS = frozenset("""
hai hain tha thi hoga hogi honge hua hui hue raha rahe rahi rahenge kya toh nahi nahin nhi bhai bhaiya yaar theek thik aur woh vo ye yeh isko isme ismein iska iski iske
isne usko usme usmein uska uski uske kar karo kare karna karne kiya liye baad pehle phir abhi ab matlab acha accha achha haan agar bhi ka ki ke ko mein kuch koi
kaise kyun kyu kaun kitna kitne wala wali wale padega padegi likhna likh batana bolna bol bolta dekh dekhna dekhenge sakte sakta sakti chahiye utha laga banda apne apna
wagairah magar lekin waise ruk jao teri tera meri mera hamare hum mujhe humko isliye kyunki sab bahut zyada thoda
kis pe na se tak kab kahan jab yahan wahan itna itni itne jitna
""".split())
# Words that are Hindi AND ordinary English ("to", "hi", "me", "do", "main"): not in HINDI_WORDS, but counted as Hindi in a sentence that already has two plain Hindi words
# ("drawing mode to bahut hi crazy hai": 03bc5a6f seq 64).
_AMBIGUOUS_HINDI = frozenset("to hi me do main".split())
# Self-directed English filler ("Okay okay that's fine", "right", "hmm", "yeah", "not an issue"): it neither adds to nor dilutes the Hindi share, and an English sentence made
# of nothing else asks and tells nothing (03bc5a6f seq 41: "Usko bolna chahie. Okay okay that's fine." was answered).
_FILLER_PHRASE = re.compile(r"\bnot an issue\b|\bthat(?:'s| is) (?:fine|ok|okay|good|right|true)\b|\bno (?:problem|worries)\b", re.I)
_FILLER_TOKENS = frozenset("""okay ok oky alright right hmm hm hmmm mm mmm mhm umm um uh er ah oh yeah yes yep yup fine so well sure cool nice good great hi
that's thats that it's its is just""".split())
# Words aimed at the interviewer: "you", "please", "sir", "aap ..." ("aapne itna sab bola, toh usmein koi response nahi aayega", seq 22: a remark about what they said, kept addressed:
# an extra check-in is cheaper than a missed question), "can I". A mostly-Hindi sentence that has one still goes to the model/gate.
_ADDRESSES_INTERVIEWER = re.compile(
    r"\b(?:you|your|you're|please|pls|sir|ma'?am|madam|interviewer|aap\w*|tum\w*|bata(?:iye|ao|o)|bata (?:sakte|sakti)|dijiye|karo na)\b|\b(?:can|could|may|should|shall) (?:i|we)\b",
    re.I)
# An English sentence that TELLS the interviewer what they will do ("I will use a hash map"): kept addressed even in a mostly-Hindi utterance.
_TELLS = re.compile(r"\b(?:let me|i(?:'ll| will| would| can| think| want| need)|i'd|we (?:can|could|should|will))\b", re.I)
HINDI_SHARE = 0.4
# A Hindi ask of the interviewer (audit 2026-12-12: "kya main extra space use kar sakta hoon" was silenced by the word list). Three shapes, each left to the
# model instead of being placed as muttering: a second-person or request form ("aap", "tum", "bataiye", "samjha do", "kar sakte ho"); a sentence that OPENS
# with the yes/no particle "kya" ("kya array sorted hai"), unless what follows is the speaker deliberating ("kya karna hai", "kya batana hai ismein", "kya hoga");
# and a first-person "can I" ("main ... kar sakta hoon") beside a particle or a question mark. A particle in the middle or at the end of muttering
# ("isko chahiye kya", "likhna padega kya bhai") is still muttering: every 03bc5a6f aside stays placed as before. A heuristic, like the word list.
_HINDI_SECOND_PERSON = re.compile(
    r"\b(?:aap\w*|tum\w*|bata(?:iye|ie|ao|o|do|dijiye)|bol(?:iye|ie|o)|samjha(?:iye|ie|o|do|dijiye)|dijiye|dijie|de do|dedo|karo na|"
    r"(?:sakte|sakti) (?:ho|hain)\s*(?:kya|na)?\s*[?]|(?:sakte|sakti) ho)\b", re.I)
_HINDI_PARTICLE = re.compile(r"\b(?:kya|kaise|kyun|kyu|kyon|kaun|kaunsa|kitna|kitne|kitni|kab|kahan)\b", re.I)
_HINDI_LEAD_IN = re.compile(r"^\s*(?:(?:theek hai|thik hai|accha|achha|acha|haan|toh|to|aur|okay|ok|so|well|hmm+|umm?|uh+|sir|bhai)\b[,\s]*)+", re.I)
_HINDI_KYA_OPENS = re.compile(r"^kya\b(?!\s+(?:kar\w*|batana|bolna|bolu\w*|likhna|likhu\w*|dekhna|hoga|hogi|hua|hai\b|tha\b|pata|bhai|yaar)\b)\s+\w+", re.I)
_HINDI_CAN_I = re.compile(r"\b(?:main|mai|hum|mein|me)\b[^.?!]*\b(?:sakta|sakti|sakte)\s+(?:hoon|hun|hu|hain|hai)\b|\b(?:sakta|sakti)\s+(?:hoon|hun|hu)\b", re.I)
_HINDI_TAG = re.compile(r"\b(?:sahi|correct|right|theek|thik)\s+hai\s+(?:na|kya)\s*\?", re.I)
_SENTENCE_SPLIT = re.compile(r"(?<=[.?!])\s+")


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z']+", _FILLER_PHRASE.sub(" ", (text or "").lower()))


def _content_tokens(text: str) -> list[str]:
    """The words of the text without the self-directed filler (okay, right, hmm, yeah, fine, so, "that's fine", "not an issue")."""
    return [w for w in _tokens(text) if w not in _FILLER_TOKENS]


def _hindi_share(text: str) -> tuple[float, int]:
    """(Hindi share of the content tokens, Hindi count): filler tokens neither count nor dilute."""
    words = _content_tokens(text)
    hindi = sum(1 for w in words if w in HINDI_WORDS)
    if hindi >= 2:
        hindi += sum(1 for w in words if w in _AMBIGUOUS_HINDI)
    return (hindi / len(words) if words else 0.0), hindi


def _filler_only(sentence: str) -> bool:
    return not _content_tokens(sentence)


def is_hindi_ask(text: str) -> bool:
    """A Hindi or Hindi-English utterance shaped as an ask of the interviewer (see the comment on `_HINDI_SECOND_PERSON`): never placed by the word list,
    the model decides. Only for words that are Hindi at all (two Hindi words or more)."""
    t = text or ""
    if _hindi_share(t)[1] < 2:
        return False
    if _HINDI_SECOND_PERSON.search(t) or _HINDI_TAG.search(t):
        return True
    if _HINDI_CAN_I.search(t) and (_HINDI_PARTICLE.search(t) or "?" in t):
        return True
    return any(_HINDI_KYA_OPENS.match(_HINDI_LEAD_IN.sub("", x.strip())) for x in _SENTENCE_SPLIT.split(t.strip()))


def is_question_shaped(text: str) -> bool:
    """Words that may be a question, in English or Hindi: any question cue, a Hindi ask, or a Hindi question particle in Hindi words. A turn of this shape
    that was met with silence is not lost: it stays owed for a while (`AddressedState.silenced_ask`)."""
    t = text or ""
    return has_question_cue(t) or is_hindi_ask(t) or (_hindi_share(t)[1] >= 2 and bool(_HINDI_PARTICLE.search(t)))


def repeats(text: str, earlier: str) -> bool:
    """The candidate says again what they asked before (the same words, or half of the shorter one's content words shared)."""
    a, b = " ".join(_tokens(text)), " ".join(_tokens(earlier))
    if not a or not b:
        return False
    if a == b:
        return True
    x, y = echo_stems(text), echo_stems(earlier)
    return bool(x and y) and len(x & y) * 2 >= min(len(x), len(y)) and len(x & y) >= 1


def _follows_their_question(text: str, last_line: str) -> bool:
    """A Hindi-English utterance straight after the interviewer's question whose own English content words are the question's words answers it ("Constraints
    wagairah dekh rahenge" after "any questions about the constraints?"): not muttering. A Hindi question with no address word and no such overlap is thinking aloud."""
    if not (last_line or "").rstrip().endswith("?"):
        return False
    english = " ".join(w for w in _content_tokens(text) if w not in HINDI_WORDS and w not in _AMBIGUOUS_HINDI)
    return bool(echo_stems(english) & echo_stems(last_line))


def is_hindi_self_talk(text: str, *, interviewer_name: str = "", last_line: str = "") -> bool:
    """Mostly romanised-Hindi words (>= HINDI_SHARE of the content words, at least two), with nothing aimed at the interviewer: no "you/please/sir", no "aap" in a question
    or request, no name, no request (a hint, a different problem...), no English question of three words or more and no English sentence that tells them something.
    Self-directed English filler ("okay okay that's fine", "right", "hmm") is taken out first and judged per sentence: a Hindi sentence followed by a filler-only English one
    is still self-talk. After the interviewer's question, words that answer it in content are an answer (`last_line`). See the comment on HINDI_WORDS: a heuristic."""
    t = text or ""
    share, hindi = _hindi_share(t)
    if hindi < 2 or share < HINDI_SHARE:
        return False
    if _ADDRESSES_INTERVIEWER.search(t) or is_strong_request(t, reveal=False) or _follows_their_question(t, last_line) or is_hindi_ask(t):
        return False
    name = (interviewer_name or "").strip().split(" ")[0].lower()
    if name and re.search(rf"\b{re.escape(name)}\b", t.lower()):
        return False
    for sentence in _SENTENCE_SPLIT.split(t.strip()):
        if _filler_only(sentence):
            continue                           # "Okay okay that's fine.": says nothing to anyone
        if _ADDRESSES_INTERVIEWER.search(sentence):
            return False
        words = _content_tokens(sentence)
        english = _hindi_share(sentence)[0] < 0.25
        asks = sentence.rstrip().endswith("?") or bool(_YES_NO_START.match(sentence.strip().lower()) or _WH_START.match(sentence.strip().lower()))
        if english and len(words) >= 3 and (asks or _TELLS.search(sentence)):
            return False                       # an English question (or something told to them) inside it: that one may be for the interviewer
    return True


def answers_question_in_content(text: str, last_line: str) -> bool:
    """Their words share a content word with the question the interviewer asked ("the complexity is n log n" after "what is the time complexity?")."""
    return bool(echo_stems(text) & echo_stems(last_line))


def classify_by_rules(text: str, *, last_line: str, reading: bool, typing: bool, ask_armed: bool, on_problem: bool = True,
                      volume: str | None = None, interviewer_name: str = "", workspace: bool | None = None,
                      answer_window: bool | None = None) -> Addressed | None:
    """Place an utterance by rule, in order of certainty; `None` means the rules cannot tell. A question or a request is never placed as
    thinking aloud or reading (an extra check-in is cheaper than a missed question): anything carrying a cue goes to the model unless it is a plain ask.
    On a problem (decided 2026-10-21, live round 3e574171) a filler-only utterance ("Hmm") and words that are the problem's own text with no ask in them
    are for nobody, even straight after a question: they come before the "answers the last question" rule.
    Audit 2026-12-12: (1) the answer rule holds only inside the answer window (`answer_window`: True, False, or None when the caller does not know when
    the question was asked, which keeps the old "any time after it") or for words that share a content word with the question while they are not typing;
    (2) the quiet-voice rule comes AFTER the answer rule: a quiet reply right after a question is an answer; (3) the coding-round rules (quiet voice,
    self-talk openers, narration while typing) need a code or board workspace in use (`workspace`; None = every problem, as before), so a behavioural
    or hiring-manager question never loses an answer to them; (4) a Hindi ask is left to the model.
    `volume` ("quiet" | "normal" | "loud" | None) only ever adds the quiet rule: a loud utterance is never placed by it."""
    if ask_armed or QUICK_QUESTION.search(text):
        return "to_interviewer"
    if is_hindi_self_talk(text, interviewer_name=interviewer_name, last_line=last_line):
        return "thinking_aloud"            # before "answers the last question": mostly-Hindi muttering after a question is not the answer (03bc5a6f seq 25, 79-80)
    coding = on_problem and workspace is not False
    strong = is_strong_request(text, reveal=False)
    if on_problem and not strong:
        if _FILLER_ONLY.match(text or ""):
            return "thinking_aloud"
        if reading and not asks_inside_readout(text):
            return "reading_problem"
    # Their next words answer what the interviewer just asked (a question, or "walk me through..."), inside the answer window.
    if (last_line or "").rstrip().endswith("?") or awaiting_answer(last_line):
        if answer_window is not False or (not typing and answers_question_in_content(text, last_line)):
            return "to_interviewer"
    if coding and not strong and volume == "quiet" and not has_question_cue(text) and not is_hindi_ask(text):
        return "thinking_aloud"
    if is_strong_request(text, reveal=not reading):
        return "to_interviewer"
    if reading:
        # Reading the statement aloud: only a real yes/no ask inside it ("..., is the array sorted") takes it out of the read-out.
        return None if asks_inside_readout(text) else "reading_problem"
    if has_question_cue(text) or is_hindi_ask(text):
        return None                    # a question to themselves ("and what could zero decode to?") is exactly what the rules cannot place
    if coding and (is_self_talk(text) or typing):
        if has_direct_ask_cue(text):
            return None                # a request ("explain example two", "I'd prefer java") typed over or muttered: the model and the gate decide
        return "thinking_aloud"
    return None


def lean(text: str, *, since_problem_s: float | None, overlaps_problem: bool = False, on_problem: bool = False,
         code_changing: bool | None = None) -> Addressed:
    """The fallback when the model is not asked or fails: silence only for words that clearly are the problem read out (they share words with it, early),
    clear self-talk on a problem, or anything said while their code is changing (`code_changing`, audit 2026-12-12: a failed check never interrupts typing; a
    question-shaped turn silenced this way stays owed, see `AddressedState.silenced_ask`). Everything else is `unclear`, which the gate answers with a
    normal reply when the check failed. `code_changing=None` (the caller does not know) keeps the question-never-silenced lean."""
    if code_changing and not is_strong_request(text):
        return "thinking_aloud"
    if has_question_cue(text):
        return "unclear"
    if overlaps_problem and since_problem_s is not None and since_problem_s < READING_LEAN_S:
        return "reading_problem"
    if on_problem and is_self_talk(text):
        return "thinking_aloud"
    return "unclear"


def apply_volume(result: Addressed, text: str, volume: str | None) -> Addressed:
    """The model check is asked once, before the utterance's volume is known (audit 2026-12-12: it was asked a second time for a quiet or loud utterance).
    The volume is applied to its answer here, as the prompt describes it: an `unclear` said quietly with no ask in it is self-talk, an `unclear` said
    loudly with a question in it is for the interviewer. A clear answer from the model is never changed."""
    if result != "unclear" or volume not in ("quiet", "loud"):
        return result
    cue = has_question_cue(text) or is_hindi_ask(text)
    if volume == "quiet":
        return result if cue else "thinking_aloud"
    return "to_interviewer" if cue else result


def answers_checkin(text: str) -> Literal["thinking", "for_me"]:
    """Their reply to "is that one for me?": anything but a clear "just thinking" counts as for the interviewer. A question or a request inside the
    reply ("no, can you give me a hint", "no that was a question") is for the interviewer before any thinking word is read."""
    t = text or ""
    if _NOT_FOR_YOU.search(t):
        return "thinking"
    if (_DIRECT_NO_SORRY.search(t) or is_strong_request(t) or is_ask_cue(t) or has_question_cue(t) or _WH_ANYWHERE.search(t)
            or _FOR_YOU.search(t)):
        return "for_me"
    if _THINKING_REPLY.search(t) and not _YES_START.search(t):
        return "thinking"
    return "for_me"


SCHEMA = {"type": "object", "properties": {"addressed": {"enum": list(ADDRESSED_VALUES)}, "confidence": {"type": "number"}},
          "required": ["addressed", "confidence"]}

PROMPT = """You watch a mock interview. Decide who the candidate's latest words are for. Answer with JSON only: {"addressed": ..., "confidence": 0 to 1}.
- to_interviewer: they ask or tell the interviewer something. Example: "Can the string be empty?"
- thinking_aloud: they talk to themselves while working. Example: "Okay so if I take the first digit, then the rest..."
- reading_problem: they read the problem statement aloud. Example: "Given a string of digits, return the number of ways to decode it."
- unclear: you cannot tell. Example: "What happens with zero?"
A question the candidate asks themselves while working is thinking_aloud only when it is clearly rhetorical; when in doubt answer unclear.
The facts may include the candidate's speech volume compared with their usual: quiet speech is usually self-talk; clear, loud speech with a question is for the interviewer.
The facts may say how long ago the interviewer last asked a question and whether the candidate has answered it: words soon after an unanswered question are usually its answer; long after it, or once it is answered, judge the words on their own. Words said while their code is changing are usually thinking_aloud unless they ask something."""


def _messages(*, last_line: str, text: str, phase: str, problem_excerpt: str, typing: bool, recent: list[str], volume: str | None = None,
              since_question_s: float | None = None, question_answered: bool | None = None) -> list[dict]:
    question = ""
    if since_question_s is not None:
        question = (f"Seconds since the interviewer last asked a question: {max(0, int(since_question_s))}\n"
                    + (f"The candidate has already answered that question: {'yes' if question_answered else 'no'}\n" if question_answered is not None else ""))
    facts = (f"Round phase: {phase}\nProblem: {(problem_excerpt or '')[:400]}\nInterviewer's last line: {last_line}\n" + question
             + f"Candidate's code is changing right now: {'yes' if typing else 'no'}\n"
             + (f"Speech volume compared with their usual: {volume}\n" if volume in ("quiet", "normal", "loud") else "")
             + f"Candidate's recent utterances: {' | '.join(recent[-3:]) if recent else '(none)'}\nCandidate's latest words: {text}")
    return [{"role": "system", "content": PROMPT}, {"role": "user", "content": facts}]


async def classify_by_model(chat: Any, *, last_line: str, text: str, phase: str, problem_excerpt: str, typing: bool, recent: list[str],
                            since_problem_s: float | None, overlaps_problem: bool = False, on_problem: bool = False,
                            volume: str | None = None, timeout_s: float = ADDRESSED_TIMEOUT_S, raw: dict | None = None,
                            since_question_s: float | None = None, question_answered: bool | None = None,
                            code_changing: bool | None = None) -> tuple[Addressed, float, str]:
    """(result, confidence, source): source is "model" or "fallback" (a timeout, an error, an answer that is not one of the four, which fall to `lean`).
    A model answer below the confidence threshold is `unclear` (the label it gave is kept in `raw["label"]` when a dict is passed). Never raises.
    One call, one budget (`timeout_s`). The model is told how long ago the interviewer asked, whether that was answered and whether code is changing;
    on a failure the lean is silence while code is changing (`code_changing`) and `unclear` otherwise (the gate then replies)."""
    try:
        if hasattr(chat, "with_temperature"):
            chat = chat.with_temperature(ADDRESSED_TEMPERATURE)
        messages = _messages(last_line=last_line, text=text, phase=phase, problem_excerpt=problem_excerpt, typing=typing, recent=recent, volume=volume,
                             since_question_s=since_question_s, question_answered=question_answered)
        data, _ = await asyncio.wait_for(chat.json(messages, "addressed_check", SCHEMA, ADDRESSED_MAX_TOKENS), timeout_s)
        label = str((data or {}).get("addressed") or "").strip().lower()
        confidence = float((data or {}).get("confidence"))
        if label in ADDRESSED_VALUES:
            if raw is not None:
                raw["label"] = label
            if label in ("thinking_aloud", "reading_problem") and (is_strong_request(text) or is_ask_cue(text) or is_hindi_ask(text)):
                label = "unclear"           # the model placed an ask as talk to themselves: it is checked in on, never silenced
            return ("unclear" if confidence < ADDRESSED_THRESHOLD else label), confidence, "model"   # type: ignore[return-value]
        logger.warning("addressed check outside the four values: %r", label)
    except Exception as exc:  # noqa: BLE001 - a check that cannot be made never blocks the reply
        logger.warning("addressed check failed: %s: %s", type(exc).__name__, exc)
    return lean(text, since_problem_s=since_problem_s, overlaps_problem=overlaps_problem, on_problem=on_problem, code_changing=code_changing), 0.0, "fallback"


@dataclass
class AddressedState:
    checkin_used: set[str] = field(default_factory=set)    # items (problems) checked in on; asked again there only CHECKIN_EVERY_S after the last one
    thinking_items: set[str] = field(default_factory=set)  # items where the candidate said they are thinking: stay quiet there
    reading_said: set[str] = field(default_factory=set)    # items where the reading remark was said
    direct_only_items: set[str] = field(default_factory=set)   # items where the interviewer invited questions: only a specific ask is answered there
    checkin_at: float | None = None
    checkin_item: str | None = None
    nudged: bool = False
    ask_armed_until: float | None = None
    checkin_last_at: float | None = None    # when the last check-in was decided (any item): the next one on the same item waits CHECKIN_EVERY_S from here
    # The interviewer's last question (audit 2026-12-12): when it was heard, when the candidate first answered it (None = not yet), and how many of their
    # turns since were not an answer (a filler does not count). `answer_window` reads these; a line that asks nothing clears them.
    question_at: float | None = None
    answer_at: float | None = None
    question_turns: int = 0
    # A question-shaped turn that was met with silence (placed as thinking aloud): {"text", "at", "item_id"}. It stays owed until a few seconds of quiet
    # (it is answered then), until they repeat it (answered then), or until they say something else, the interviewer speaks, the item changes or it is too old.
    silenced_ask: dict | None = None

    def note_interviewer_line(self, asks: bool, now: float) -> None:
        """The candidate heard an interviewer line (never one of the addressed remarks): a question opens the answer window, anything else closes it."""
        self.question_at, self.answer_at, self.question_turns = (now if asks else None), None, 0

    def answer_window(self, at: float, tuning: "AddressedTuning | None" = None, code_changing: bool = False) -> bool | None:
        """Do words that began at `at` fall inside the answer window of the interviewer's last question? None when no question's time is known (an old
        checkpoint, a history filled without the voice): the caller then keeps the old rule. Inside: within `answer_window_s` of the question or of their
        first answer to it, or the first thing they say after it (fillers aside) within `answer_first_turn_s`, unless their code is changing by then (they
        went back to the code: what they say over it is narration unless it shares the question's words)."""
        if self.question_at is None:
            return None
        t = tuning or AddressedTuning()
        anchor = self.answer_at if self.answer_at is not None else self.question_at
        if at - anchor <= t.answer_window_s:
            return True
        return self.answer_at is None and self.question_turns == 0 and not code_changing and at - self.question_at <= t.answer_first_turn_s

    def note_candidate_turn(self, result: str | None, text: str, now: float) -> None:
        """A candidate turn was placed (by rule, or later by the model): an answer marks the question answered; anything else but a filler uses up the
        "first thing said after the question" allowance."""
        if self.question_at is None:
            return
        if result == "to_interviewer":
            if self.answer_at is None:
                self.answer_at = now       # the FIRST answer anchors the window: later turns never stretch it (never a chain of "answers")
        elif not _FILLER_ONLY.match(text or ""):
            self.question_turns += 1

    def to_dict(self) -> dict:
        return {"checkin_used": sorted(self.checkin_used), "thinking_items": sorted(self.thinking_items), "reading_said": sorted(self.reading_said),
                "direct_only_items": sorted(self.direct_only_items),
                "checkin_at": self.checkin_at, "checkin_item": self.checkin_item, "nudged": self.nudged, "ask_armed_until": self.ask_armed_until,
                "checkin_last_at": self.checkin_last_at, "question_at": self.question_at, "answer_at": self.answer_at,
                "question_turns": self.question_turns, "silenced_ask": dict(self.silenced_ask) if self.silenced_ask else None}

    @classmethod
    def from_dict(cls, d: dict | None) -> "AddressedState":
        d = d or {}
        silenced = d.get("silenced_ask")
        return cls(checkin_used=set(d.get("checkin_used") or ()), thinking_items=set(d.get("thinking_items") or ()),
                   reading_said=set(d.get("reading_said") or ()), direct_only_items=set(d.get("direct_only_items") or ()), checkin_at=d.get("checkin_at"), checkin_item=d.get("checkin_item"),
                   nudged=bool(d.get("nudged", False)), ask_armed_until=d.get("ask_armed_until"),
                   checkin_last_at=d.get("checkin_last_at"), question_at=d.get("question_at"), answer_at=d.get("answer_at"),
                   question_turns=int(d.get("question_turns") or 0),
                   silenced_ask=dict(silenced) if isinstance(silenced, dict) and silenced.get("text") else None)
