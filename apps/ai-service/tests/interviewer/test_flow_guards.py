"""The guards that kept the questioning from following the candidate (audit section 3, 2026-12-12).

- The loop rule counts only questions that went unanswered, and needs more shared words in rounds that stay on one subject (design, LLD,
  behavioural, hiring manager).
- A question that was answered may be asked in the same words again later in the round (the next problem, the next story).
- An acknowledging restatement followed by a question keeps its acknowledgement.
- A question still open is said in place of a neutral line when the turn was held back for trying to ask it again.
"""
import asyncio

import pytest

from app.interviewer.conductor import answers
from app.interviewer.said import LOOP_AT, NEUTRAL_LINES, QUESTION_LINES, SaidTracker
from app.interviewer.talker import acknowledgement_of
from tests.interviewer.fakes import say
from tests.interviewer.test_talker import _turn_text, make

CACHE_1 = "How would the cache service handle a sudden burst of traffic?"
CACHE_2 = "And what does the cache service store for each session?"
CACHE_3 = "What happens to the cache service when a node restarts?"


def tracker(*sentences):
    """Each sentence said in a turn of its own (turn ids "1", "2", ...)."""
    said = SaidTracker()
    for n, s in enumerate(sentences, start=1):
        said.add(s, str(n))
    return said


# ---- the loop rule: unanswered questions only

def test_three_questions_on_one_thing_with_no_answer_are_a_loop():
    said = tracker(CACHE_1, CACHE_2)
    assert len(said.question_loop(CACHE_3)) >= LOOP_AT


def test_going_deeper_after_good_answers_is_not_a_loop():
    said = SaidTracker()
    said.add(CACHE_1, "1")
    said.mark_answered()
    said.add(CACHE_2, "2")
    said.mark_answered()
    assert said.question_loop(CACHE_3) == []
    # ...and a sixth question on the thread is still fine while each one before it was answered
    for n, q in enumerate(["How big can the cache service grow before eviction starts?", "Which eviction policy would the cache service use?"], start=3):
        said.add(q, str(n))
        said.mark_answered()
    assert said.question_loop("Who invalidates the cache service entries after a write?") == []


def test_one_answer_does_not_clear_a_loop_that_built_up_after_it():
    said = SaidTracker()
    said.add(CACHE_1, "1")
    said.mark_answered()                       # they answered the first
    said.add(CACHE_2, "2")                     # ...then two asks of the same thing went unanswered
    said.add("So what does the cache service store per session?", "3")
    assert len(said.question_loop("What exactly does the cache service store for a session?")) >= LOOP_AT


def test_an_answer_marks_the_question_just_asked_and_the_same_question_put_before_it_but_no_other():
    said = SaidTracker()
    said.add("Why did the team choose Kafka for the ingestion pipeline?", "1")          # never answered, another subject
    said.add(CACHE_2, "2")
    said.add("So what does the cache service store per session?", "3")
    said.mark_answered()
    state = {s.text: s.answered for s in said._said}
    assert state == {"Why did the team choose Kafka for the ingestion pipeline?": False, CACHE_2: True,
                     "So what does the cache service store per session?": True}
    assert said.open_question() == "Why did the team choose Kafka for the ingestion pipeline?"


def test_the_turn_being_spoken_is_never_marked_answered():
    said = SaidTracker()
    said.add(CACHE_1, "1")
    said.add(CACHE_2, "2")                     # the first pass of turn 2 has just said this
    assert said.open_question("2") == CACHE_1
    said.mark_answered("2")
    assert [s.answered for s in said._said] == [True, False]


def test_design_lld_behavioural_and_hiring_manager_rounds_need_three_shared_words():
    for round_type in ("system-design", "lld", "behavioural", "hiring-manager"):
        said = tracker(CACHE_1, CACHE_2)       # both unanswered; each shares only "cache" and "service" with the third
        said.for_round(round_type)
        assert said.question_loop(CACHE_3) == [], round_type
    for round_type in ("dsa", "online-assessment", "something-new"):
        said = tracker(CACHE_1, CACHE_2)
        said.for_round(round_type)
        assert len(said.question_loop(CACHE_3)) >= LOOP_AT, round_type


def test_an_open_round_still_holds_a_real_loop():
    said = tracker("How would you handle sharding the orders database across regions?",
                   "So how would you handle the sharding of that orders database?")
    said.for_round("system-design")
    assert len(said.question_loop("How exactly would you handle sharding for the orders database?")) >= LOOP_AT


# ---- the repeat rule: an answered question may be asked again later

COST = "What does that cost you in time and space?"


def test_an_unanswered_question_is_a_repeat_for_the_whole_round():
    said = tracker(COST, *[f"Statement number {i} about a completely different part of the work." for i in range(30)])
    assert said.repeat_of(COST) == COST


def test_an_answered_question_may_be_asked_in_the_same_words_later_in_the_round():
    said = SaidTracker()
    said.add(COST, "1")
    said.mark_answered()
    for i in range(3):
        said.add(f"Statement number {i} about a completely different part of the work.", str(i + 2))
    assert said.repeat_of(COST) is None                                            # the second problem, the next story
    assert said.repeat_of("What does that cost you in time and space here?") is None


def test_an_answered_question_said_again_moments_later_is_still_a_repeat():
    said = SaidTracker()
    said.add(COST, "1")
    said.mark_answered()
    said.add("And how would you test that on an empty input?", "2")
    assert said.repeat_of(COST) == COST                                            # they answered it two turns ago: asking again reads as not listening


def test_a_statement_is_a_repeat_for_the_whole_round_whether_or_not_anything_was_answered():
    said = SaidTracker()
    said.add("Take your time with it, there is no rush at all.", "1")
    said.add(COST, "2")
    said.mark_answered()
    for i in range(5):
        said.add(f"Statement number {i} about a completely different part of the work.", str(i + 3))
    assert said.repeat_of("Take your time with it, there is no rush at all.") is not None


def test_a_restored_round_counts_its_questions_as_answered_except_the_last_one():
    said = SaidTracker()
    said.seed([CACHE_1, "Okay, that works for me today.", COST])
    assert [s.answered for s in said._said if s.question] == [True, False]
    assert said.open_question() == COST


# ---- the neutral line never takes the place of a question that is still open

def test_an_open_question_is_said_in_place_of_a_neutral_line():
    said = tracker(COST)
    assert said.neutral("Hmm, okay.", open_asks=[COST]) == COST


@pytest.mark.parametrize("candidate,expected", [
    ("Wait, should I handle negative numbers too?", QUESTION_LINES),         # they asked something: it is theirs to be answered
    ("Let me trace it on the example.", ("Sure, go ahead.",)),                # they announced their next step
])
def test_what_they_just_said_still_comes_first(candidate, expected):
    said = tracker(COST)
    assert said.neutral(candidate, open_asks=[COST]) in expected


def test_a_question_they_answered_or_one_asked_twice_already_is_not_said_again_this_way():
    answered = tracker(COST)
    answered.mark_answered()
    assert answered.neutral("Hmm, okay.", open_asks=[COST]) in NEUTRAL_LINES
    twice = tracker(COST)
    twice.add(COST, "2")
    assert twice.neutral("Hmm, okay.", open_asks=[COST]) in NEUTRAL_LINES      # a third ask is never made here
    example = tracker(COST)
    assert example.neutral("Hmm, okay.", open_asks=["A sentence that was never said in this round?"]) in NEUTRAL_LINES
    assert tracker(COST).neutral("Hmm, okay.") in NEUTRAL_LINES                # with nothing held back the neutral line is unchanged


# ---- the talker marks what they answered

async def speak(turn, turn_id, echo_of=""):
    return [s async for s in turn.run([{"role": "user", "content": "hi"}], turn_id=turn_id, current_slot="core-1", candidate_said="", echo_of=echo_of)]


THREAD = ["Which part of that retry logic did you write yourself?",
          "And how did that retry logic behave when the broker was down?",
          "What would you change in that retry logic if you built it again?"]


@pytest.mark.parametrize("replies", [
    ["The backoff schedule.", "It parked them in a dead letter queue."],                      # short correct answers
    ["Haan, backoff wala part maine likha tha.", "Dead letter queue mein chala jaata tha."],    # Hinglish answers
    ["I wrote the whole consumer, the backoff and the idempotency keys on the writes.", "It kept retrying with jitter until the broker was back."],
])
def test_a_third_question_on_a_thread_is_said_when_the_first_two_were_answered(replies):
    async def go():
        turn, *_ = make([say(THREAD[0]), say(THREAD[1]), say(THREAD[2])])
        turn.is_answer = answers
        out = [await speak(turn, "1")]
        out.append(await speak(turn, "2", echo_of=replies[0]))
        out.append(await speak(turn, "3", echo_of=replies[1]))
        return turn, out

    turn, out = asyncio.run(go())
    assert out == [[THREAD[0]], [THREAD[1]], [THREAD[2]]] and turn.last.blocked == []


@pytest.mark.parametrize("replies", [
    ["Okay.", "Hmm."],                                         # acknowledgements
    ["I don't know.", "Not sure, honestly."],                  # don't-knows
    ["Sorry, which retry logic do you mean?", "Can you repeat that?"],      # questions back
    ["Pata nahi.", "Samajh nahi aaya."],                       # Hinglish don't-knows
])
def test_a_third_ask_is_still_held_when_the_first_two_went_unanswered(replies):
    async def go():
        turn, *_ = make([say(THREAD[0]), say(THREAD[1]), say(THREAD[2])])
        turn.is_answer = answers
        await speak(turn, "1")
        await speak(turn, "2", echo_of=replies[0])
        return turn, await speak(turn, "3", echo_of=replies[1])

    turn, third = asyncio.run(go())
    assert THREAD[2] not in third and [b["rule"] for b in turn.last.blocked] == ["question_loop"]


def test_without_the_answer_check_nothing_is_marked_and_the_old_rule_stands():
    async def go():
        turn, *_ = make([say(THREAD[0]), say(THREAD[1]), say(THREAD[2])])
        await speak(turn, "1")
        await speak(turn, "2", echo_of="The backoff schedule.")
        return turn, await speak(turn, "3", echo_of="It parked them in a dead letter queue.")

    turn, third = asyncio.run(go())
    assert [b["rule"] for b in turn.last.blocked] == ["question_loop"]


def test_a_retry_of_the_same_turn_does_not_mark_its_own_first_pass_answered():
    async def go():
        turn, *_ = make([say(THREAD[0]), say("Tell me about the consumer."), say(THREAD[1])])
        turn.is_answer = answers
        await speak(turn, "1")
        await speak(turn, "2", echo_of="The backoff schedule.")
        await speak(turn, "2", echo_of="The backoff schedule.")          # the second pass of turn 2 asks a question
        return turn

    turn = asyncio.run(go())
    assert {s.text: s.answered for s in turn.said._said if s.question} == {THREAD[0]: True, THREAD[1]: False}


def test_the_talkers_own_fallback_says_the_open_question_not_a_neutral_line():
    async def go():
        turn, *_ = make([say(COST), say(COST)])
        turn.is_answer = answers
        await speak(turn, "1")
        return turn, await speak(turn, "2", echo_of="Hmm, okay.")

    turn, second = asyncio.run(go())
    assert second == [COST] and [b["rule"] for b in turn.last.blocked] == ["repeat"]
    assert turn.said.neutral("Hmm.", open_asks=[COST]) in NEUTRAL_LINES              # asked twice now: never a third time this way


# ---- an acknowledging restatement followed by a question keeps its acknowledgement

@pytest.mark.parametrize("sentence,ack", [
    ("Okay, so you owned it end to end.", "Okay."),
    ("Ah, got it — so the device holds it and retries until the server acknowledges.", "Got it."),
    ("Got it, so the device holds it and retries.", "Got it."),
    ("I see. So the consumer retries with backoff.", "I see."),
    ("Alright, so three people each owned one remote.", "Alright."),
    ("Understood — the host shell was yours.", "Understood."),
    ("Sure, so you would sort it first.", "Sure."),
])
def test_acknowledgement_of_gives_the_neutral_lead_in(sentence, ack):
    assert acknowledgement_of(sentence) == ack


@pytest.mark.parametrize("sentence", [
    "So you owned it end to end.",                              # no lead-in at all
    "Right, so you owned it end to end.",                       # a verdict: it would confirm their answer
    "Yeah, so the device holds it.",                            # filler only
    "Ah, so the device holds it and retries.",
    "Exactly, the device holds it and retries.",
    "That's correct, the device holds it.",
    "You owned the host shell and the shared contracts.",
    "Great, so you owned it end to end.",                       # praise is no neutral acknowledgement
    "Okay",                                                      # nothing after it: not a lead-in
    "",
])
def test_acknowledgement_of_is_none_without_a_neutral_lead_in(sentence):
    assert acknowledgement_of(sentence) is None


OWNED = "I own it end to end."


async def reply(sentences, echo_of, **kw):
    turn, *_ = make([say(*sentences)])
    spoken = [s async for s in turn.run([{"role": "user", "content": "hi"}], turn_id="7", current_slot="core-1", candidate_said="", echo_of=echo_of, **kw)]
    return spoken, turn.last


def test_the_acknowledgement_of_a_restatement_is_said_when_a_question_follows():
    spoken, last = asyncio.run(reply(["Okay, so you owned it end to end.", "What was the hardest part of it?"], OWNED))
    assert spoken == ["Okay.", "What was the hardest part of it?"]
    assert last.blocked == [] and last.repaired[-1] == ("Okay, so you owned it end to end.", "Okay.")
    spoken, _ = asyncio.run(reply(_turn_text("Ah, got it — so the device holds it and retries until the server acknowledges. What happens when the device restarts?"),
                                  "Uh, they get stored on device and the acknowledgment gets sent to the server if there is it. If they haven't, we send it back."))
    assert spoken == ["Got it.", "What happens when the device restarts?"]


@pytest.mark.parametrize("sentences,expected", [
    (["So you owned it end to end.", "What was the hardest part of it?"], ["What was the hardest part of it?"]),                # no acknowledgement to keep
    (["Right, so you owned it end to end.", "What was the hardest part of it?"], ["What was the hardest part of it?"]),         # a verdict is not kept
    (["Okay, so you owned it end to end.", "Tell me what the hardest part was."], ["Tell me what the hardest part was."]),      # no question follows
    (["Okay, so you owned it end to end."], ["Okay."]),                                                                          # alone: the stand-in, as before
])
def test_the_restatement_itself_is_never_said_and_the_other_cases_are_unchanged(sentences, expected):
    spoken, last = asyncio.run(reply(sentences, OWNED))
    assert spoken == expected
    assert not any("owned it end to end" in s for s in spoken)


def test_after_a_reported_trace_the_confirmation_rule_is_unchanged():
    trace = ("On 3 minus 5 times 2 the signed push keeps the subtraction through the multiplication: the star pops minus 5 and pushes minus 10, "
             "so the sum is minus 7.")
    spoken, _ = asyncio.run(reply(_turn_text("That's correct, the signed push is why the subtraction carries through the multiplication and the sum is minus 7. "
                                             "What does it cost in time and space?"), trace, trace_reported=True))
    assert spoken == ["That's correct.", "What does it cost in time and space?"]


def test_an_acknowledgement_kept_before_a_question_that_is_then_held_back_stands_alone():
    spoken, last = asyncio.run(reply(["Okay, so you owned it end to end.", "Someone from the team will be in touch about next steps, okay?"], OWNED))
    assert spoken == ["Okay."] and "next_steps_promise" in [b["rule"] for b in last.blocked]


# ---- the run wires the answer check and the round's loop rule, and its own fallback keeps an open question

def test_the_run_gives_the_talker_the_answer_check_and_the_rounds_loop_rule():
    from app.interviewer.run import InterviewRun, RunDeps
    from app.interviewer.said import LOOP_SHARED, LOOP_SHARED_OPEN
    from tests.interviewer.fakes import FakeApi, FakeChat, FakeWorkspace
    from tests.interviewer.fixtures import blueprint, context
    from tests.interviewer.test_run import Clock, MemoryStore

    def run_for(round_type):
        bp = blueprint()
        bp["round"] = {**(bp.get("round") or {}), "type": round_type}
        return InterviewRun(RunDeps(blueprint=bp, context=context(), talker_chat=FakeChat([]), director_chat=FakeChat(briefs=[]), workspace=FakeWorkspace(),
                                    api=FakeApi(), store=MemoryStore(), clock=Clock(), first_token_timeout_s=0.2))

    dsa = run_for("dsa")
    assert dsa.talker.is_answer is answers and dsa.talker.said.loop_shared == LOOP_SHARED
    assert run_for("system-design").talker.said.loop_shared == LOOP_SHARED_OPEN


def test_the_runs_fallback_says_the_open_question_again_instead_of_a_neutral_line():
    from tests.interviewer.test_run import make as make_run, speak as speak_run

    ask = "How has the preparation been going for you this week?"

    async def go():
        run, deps, _ = make_run([say("Hi, I'm Siddharth.", ask), say(ask), say(ask)])
        await run.start(None)
        first = await speak_run(run)
        second = await speak_run(run, "I don't know, honestly.")
        return first, second, deps

    first, second, deps = asyncio.run(go())
    assert ask in first
    assert second == [ask]                                                      # not "Could you say a bit more about that?"
    assert all(line not in second for line in NEUTRAL_LINES)
