"""Whose turn it is (audit 2026-12-12, section 2, and cost item C6), at the level of the run: an answer counts only near its question, the coding-round
rules need a workspace, a question met with silence stays owed, the gate yields only to orders that answer the candidate, the check-in comes back after
a few minutes, and the early check is debounced."""
import asyncio
import time

from app.interviewer.addressed import SILENCED_ASK_MAX_S, AddressedTuning
from app.interviewer.lines import LINES
from tests.interviewer.fakes import say
from tests.interviewer.test_run import make
from tests.interviewer.test_run_addressed import Model, _ask, _round

QUESTION = "How would you store the counts?"
MUTTERED = "Theek hai, toh kya batana hai ismein?"        # Hindi muttering by rule (03bc5a6f), but shaped like a question


def _asked(run, text=QUESTION):
    """The interviewer's line, as the voice reports it once played."""
    run.on_conversation_item("assistant", text, False)


def _turn(deps, start):
    return next(t for t in deps.store.turns if t["speaker"] == "candidate" and t["text"].startswith(start))


# ---- 1. the answer window

def test_words_right_after_a_question_are_its_answer_even_while_typing():
    async def go():
        run, deps, clock = await _round([say("Good, a map works.")], answer={"addressed": "thinking_aloud", "confidence": 0.95})
        _asked(run)
        clock.advance(5)
        run._code_at = clock()
        out = await _ask(run, "a dictionary keyed by the character")
        return run, deps, out

    run, deps, (skipped, pieces) = asyncio.run(go())
    assert not skipped and pieces == ["Good, a map works."] and run.d.conduct_chat.calls == []      # placed by rule: no model call
    doc = _turn(deps, "a dictionary")["addressed"]
    assert doc["result"] == "to_interviewer" and doc["answer_window"] is True and doc["since_question_s"] == 5.0


def test_narration_long_after_a_question_is_not_its_answer():
    async def go():
        run, deps, clock = await _round([say("Good.")], answer={"addressed": "thinking_aloud", "confidence": 0.95})
        _asked(run)
        clock.advance(90)                                    # the question is long past: they went back to their code
        run._code_at = clock()
        out = await _ask(run, "now the loop over the string")
        return run, deps, out

    run, deps, (skipped, pieces) = asyncio.run(go())
    assert skipped and pieces == [] and run.speaker.replies == 0
    doc = _turn(deps, "now the loop")["addressed"]
    assert doc["result"] == "thinking_aloud" and doc["source"] == "rules" and doc["answer_window"] is False


def test_only_the_first_thing_said_after_a_question_can_be_its_late_answer():
    async def go(mutter_first=False, typing=False):
        run, deps, clock = await _round([say("Right.")], answer={"addressed": "thinking_aloud", "confidence": 0.95})
        _asked(run)
        clock.advance(25)
        if mutter_first:
            assert (await _ask(run, "kya karna hai isme")) == (True, [])      # muttering (by rule), not an answer: the one late turn is used up
        clock.advance(20)                                                     # 45 s after the question
        if typing:
            run._code_at = clock()
        return await _ask(run, "the loop goes over the string"), run

    (skipped, pieces), run = asyncio.run(go())
    assert not skipped and pieces and run.d.conduct_chat.calls == []      # the first thing said after thinking for a while is the answer, by rule
    (skipped, pieces), run = asyncio.run(go(typing=True))
    assert skipped and pieces == []                                       # ...unless they went back to their code: narration over it
    (skipped, pieces), run = asyncio.run(go(mutter_first=True))
    assert pieces == [] and run.d.conduct_chat.calls == ["addressed_check"]      # after another turn it is judged on its own (the model: thinking aloud)
    assert run.addressed.question_turns == 2 and run.addressed.answer_at is None


def test_a_short_answer_to_a_fresh_question_is_answered_and_marks_it_answered():
    async def go():
        run, deps, clock = await _round([say("Yes, n log n.")])
        _asked(run, "And what is the time complexity?")
        clock.advance(4)
        run.on_user_text("n log n")
        placed, answered = run._addressed_now[0], run.addressed.answer_at
        return placed, answered, clock()

    placed, answered, now = asyncio.run(go())
    assert placed == "to_interviewer" and answered == now


# ---- 3. the coding-round rules need a workspace

def _no_workspace(run):
    c = run.conductor
    c.round_rules = {**c.round_rules, "flags": {**c._flags(), "workspace": "none"}}


def test_a_behavioural_answer_is_not_silenced_by_the_self_talk_rules():
    async def go(workspace):
        run, deps, clock = await _round([say("And what did your manager say?")], answer={"addressed": "to_interviewer", "confidence": 0.9})
        if not workspace:
            _no_workspace(run)
        out = await _ask(run, "wait, I should say my manager was part of that decision too")
        return run, out

    run, (skipped, pieces) = asyncio.run(go(True))
    assert skipped and run.d.conduct_chat.calls == []                    # a coding problem: "wait, ..." is self-talk by rule
    run, (skipped, pieces) = asyncio.run(go(False))
    assert not skipped and pieces == ["And what did your manager say?"]  # a question with no workspace: the model decides, and it is answered
    assert run.d.conduct_chat.calls == ["addressed_check"]


def test_the_model_is_not_told_a_talking_part_is_a_coding_problem():
    async def go():
        run, deps, clock = await _round([])
        _no_workspace(run)
        item = run.conductor.current()
        rules = run._rule_facts("so I told the team about it", item, clock())
        return rules, run._model_facts("so I told the team about it", item, clock(), rules)

    rules, facts = asyncio.run(go())
    assert rules["on_problem"] is True and rules["workspace"] is False
    assert facts["on_problem"] is False and facts["code_changing"] is False and facts["question_answered"] is None


# ---- 6. the gate and pending orders

def test_a_waiting_order_does_not_turn_self_talk_into_a_reply():
    async def go():
        run, deps, clock = await _round([say("So, which approach are you going with?")])
        run.conductor._order("converge", "Ask which approach they are going with.", clock() - 100)       # waiting for a pause, not an answer to anything
        out = await _ask(run, "hmm let me think about the edge cases")
        return run, deps, out

    run, deps, (skipped, pieces) = asyncio.run(go())
    assert not skipped and pieces == [] and run.speaker.replies == 0 and not deps.talker_chat.calls     # the gate kept the silence
    assert [o.kind for o in run.conductor.pending_orders()] == ["converge"]                              # and the order still waits for its pause


def test_an_order_that_answers_the_candidate_is_said_whatever_the_words_look_like():
    async def go(kind, at_offset):
        run, deps, clock = await _round([say("Zero decodes to nothing.")])
        run.on_user_text("hmm let me think about the edge cases")
        run.conductor._order(kind, "Answer it.", clock() + at_offset)
        pieces = [p async for p in run.reply("hmm let me think about the edge cases")]
        return pieces

    assert asyncio.run(go("answer_question", -100)) == ["Zero decodes to nothing."]      # an owed answer
    assert asyncio.run(go("wrap_up_now", -100)) == ["Zero decodes to nothing."]          # an urgent order
    assert asyncio.run(go("converge", 0)) == ["Zero decodes to nothing."]                # an order this very turn made: it responds to their words
    assert asyncio.run(go("converge", -100)) == []                                       # any other waits


def test_unclear_words_with_an_order_waiting_get_the_reply_not_a_checkin():
    async def go():
        run, deps, clock = await _round([say("Which approach are you going with?")], answer={"addressed": "unclear", "confidence": 0.9})
        run.conductor._order("converge", "Ask which approach they are going with.", clock() - 100)
        return await _ask(run, "What would that decode to?")

    skipped, pieces = asyncio.run(go())
    assert not skipped and pieces == ["Which approach are you going with?"]


# ---- 5. the check-in comes back after a few minutes

def _checkin_round(tuning=None):
    async def go():
        run, deps, clock = await _round([say("Zero is not allowed."), say("Sure."), say("Empty decodes one way.")], answer={"addressed": "unclear", "confidence": 0.9})
        if tuning is not None:
            run.d.addressed = tuning
        first = await _ask(run, "What would that decode to?")                 # the check-in
        await _ask(run, "yes")                                                # for me: answered
        soon = await _ask(run, "And what about leading zeros?")               # unclear again, moments later: a normal reply
        clock.advance(181)
        later = await _ask(run, "And what about an empty string?")
        return run, first, soon, later
    return asyncio.run(go())


def test_a_checkin_is_allowed_again_after_a_few_minutes():
    run, first, soon, later = _checkin_round()
    assert first[1][0] in LINES["addressed:checkin"] and soon[1][0] not in LINES["addressed:checkin"]
    assert later[1] and later[1][0] in LINES["addressed:checkin"]
    assert run.addressed.checkin_last_at is not None and len(run.addressed.checkin_used) == 1


def test_a_checkin_stays_once_per_problem_when_the_setting_is_zero():
    run, first, soon, later = _checkin_round(AddressedTuning(checkin_every_s=0.0))
    assert first[1][0] in LINES["addressed:checkin"]
    assert later[1] and later[1][0] not in LINES["addressed:checkin"]


def test_just_thinking_still_silences_the_problem_after_the_interval():
    async def go():
        run, deps, clock = await _round([], answer={"addressed": "unclear", "confidence": 0.9})
        await _ask(run, "What would that decode to?")
        await _ask(run, "just thinking")
        clock.advance(400)
        return run, await _ask(run, "the digits at the end matter here")

    run, (skipped, pieces) = asyncio.run(go())
    assert pieces == [] and run.speaker.replies == 0                       # no second check-in: they told us


# ---- 2. a question met with silence stays owed

def test_a_muttered_question_is_answered_once_after_a_few_seconds_of_quiet():
    async def go():
        run, deps, clock = await _round([say("You return the number of ways.")])
        skipped, _ = await _ask(run, MUTTERED)
        owed = dict(run.addressed.silenced_ask or {})
        clock.advance(3)
        await run.tick()
        early = run.speaker.replies
        clock.advance(4)                                     # 7 s of quiet: nobody spoke, nothing typed
        await run.tick()
        first, late = run.speaker.replies, run.answer_late
        clock.advance(30)
        await run.tick()
        return skipped, owed, early, first, late, run

    skipped, owed, early, first, late, run = asyncio.run(go())
    assert skipped and owed["text"] == MUTTERED and early == 0
    assert first == 1 and late == MUTTERED                   # answered as a late answer to those words
    assert run.speaker.replies == 1 and run.addressed.silenced_ask is None      # once: never a loop


def test_the_owed_question_waits_while_they_type_and_is_dropped_when_too_old():
    async def go():
        run, deps, clock = await _round([say("You return the number of ways.")])
        await _ask(run, MUTTERED)
        for _ in range(int(SILENCED_ASK_MAX_S // 5) + 1):    # typing all along
            clock.advance(5)
            run._code_at = clock()
            await run.tick()
        clock.advance(7)                                     # now quiet, but the question is too old to answer out of the blue
        await run.tick()
        return run

    run = asyncio.run(go())
    assert run.speaker.replies == 0 and run.addressed.silenced_ask is None and run.answer_late is None


def test_anything_else_they_say_or_the_interviewer_says_settles_the_owed_question():
    async def go(then):
        run, deps, clock = await _round([say("Fine.")])
        await _ask(run, MUTTERED)
        assert run.addressed.silenced_ask is not None
        then(run)
        clock.advance(10)
        await run.tick()
        return run

    def moved_on(run):
        run.on_user_text("hmm")
        assert run.skip_reply("hmm")

    run = asyncio.run(go(moved_on))                                                              # they said something else
    assert run.addressed.silenced_ask is None and run.speaker.replies == 0
    run = asyncio.run(go(lambda run: _asked(run, "Sure, carry on with that approach.")))            # the interviewer spoke
    assert run.addressed.silenced_ask is None and run.speaker.replies == 0


def test_saying_the_silenced_question_again_gets_the_reply():
    async def go():
        run, deps, clock = await _round([say("You return the number of ways.")])
        first = await _ask(run, MUTTERED)
        clock.advance(2)
        second = await _ask(run, "toh kya batana hai ismein")
        return deps, first, second

    deps, first, second = asyncio.run(go())
    assert first == (True, []) and second == (False, ["You return the number of ways."])
    assert _turn(deps, "toh kya")["addressed"]["source"] == "repeat"


def test_muttering_that_is_not_a_question_is_not_owed_and_nothing_is_owed_where_questions_were_invited():
    async def go(text, direct=False):
        run, deps, clock = await _round([])
        if direct:
            run.addressed.direct_only_items.add(run.conductor.current().item_id)
        await _ask(run, text)
        clock.advance(10)
        await run.tick()
        return run

    run = asyncio.run(go("hmm let me think about the edge cases"))
    assert run.addressed.silenced_ask is None and run.speaker.replies == 0
    run = asyncio.run(go(MUTTERED, direct=True))
    assert run.addressed.silenced_ask is None and run.speaker.replies == 0


def test_a_failed_check_is_silent_while_code_changes_and_the_question_is_answered_when_they_stop():
    async def go():
        run, deps, clock = await _round([say("It returns the count.")], answer={"addressed": "to_interviewer", "confidence": 1}, delay=3.0)
        run.d.addressed = AddressedTuning(timeout_s=0.05)
        run._code_at = clock()                               # their code is changing
        skipped, pieces = await _ask(run, "and what should this return")
        owed = run.addressed.silenced_ask is not None
        clock.advance(7)
        await run.tick()
        return run, deps, skipped, pieces, owed

    run, deps, skipped, pieces, owed = asyncio.run(go())
    assert not skipped and pieces == [] and owed             # no interruption of the typing on a failed check...
    assert _turn(deps, "and what should")["addressed"]["source"] == "fallback"
    assert run.speaker.replies == 1 and run.answer_late == "and what should this return"      # ...and the question is not lost


def test_a_failed_check_on_a_question_with_no_code_changing_still_gets_a_reply():
    async def go():
        run, deps, clock = await _round([say("It returns the count.")], answer={"addressed": "to_interviewer", "confidence": 1}, delay=3.0)
        run.d.addressed = AddressedTuning(timeout_s=0.05)
        return await _ask(run, "so the loop starts at the second element")       # not a question, no rule places it

    skipped, pieces = asyncio.run(go())
    assert not skipped and pieces == ["It returns the count."]                    # reply rather than a check-in or silence


def test_the_owed_question_survives_a_checkpoint_and_the_clock_shift():
    async def go():
        run, deps, clock = await _round([])
        _asked(run)
        await _ask(run, MUTTERED)
        doc = run.addressed.to_dict()
        before = (run.addressed.question_at, run.addressed.silenced_ask["at"])
        clock.advance(50)                                    # away for 50 s: the run's clocks stop
        run._shift_run_clocks(50.0)
        return doc, before, run.addressed

    doc, before, st = asyncio.run(go())
    assert doc["silenced_ask"]["text"] == MUTTERED and doc["question_at"] is not None
    assert st.question_at == before[0] + 50.0 and st.silenced_ask["at"] == before[1] + 50.0


# ---- 7 (C6). the early check is debounced

SEGMENTS = ["so maybe we could try", "something like a sliding window", "over the whole string"]


def _early_run(debounce):
    run, deps, _ = make([])
    run.d.addressed_mode = "on"
    run.d.addressed = AddressedTuning(early_debounce_s=debounce)
    run.d.conduct_chat = Model({"addressed": "to_interviewer", "confidence": 0.95})
    run.begun.set()
    return run


def test_segments_in_quick_succession_pay_for_one_early_check():
    async def go():
        run = _early_run(0.05)
        for seg in SEGMENTS:
            run.on_user_transcript(seg, True, 0.0)
            await asyncio.sleep(0)
        mid = len(run.d.conduct_chat.calls)
        await asyncio.sleep(0.15)
        sent = len(run.d.conduct_chat.calls)
        run.on_user_text(" ".join(SEGMENTS))
        await asyncio.sleep(0.01)
        return mid, sent, len(run.d.conduct_chat.calls), run._addr_ctx

    mid, sent, after, ctx = asyncio.run(go())
    assert mid == 0                              # nothing was sent while segments kept arriving (each used to send a request and cancel the last)
    assert sent == 1 and after == 1 and ctx.get("early") is True      # one call for the whole turn, reused at its end


def test_the_end_of_the_turn_cuts_the_debounce_short():
    async def go():
        run = _early_run(30.0)
        run.on_user_transcript(" ".join(SEGMENTS), True, 0.0)
        await asyncio.sleep(0.01)
        waiting = len(run.d.conduct_chat.calls)
        started = time.monotonic()
        run.on_user_text(" ".join(SEGMENTS))
        _, task = run._addressed_now
        await asyncio.wait_for(task, 1.0)
        return waiting, len(run.d.conduct_chat.calls), time.monotonic() - started, run._addr_ctx

    waiting, calls, took, ctx = asyncio.run(go())
    assert waiting == 0 and calls == 1 and took < 1.0 and ctx["result"] == "to_interviewer" and ctx.get("early") is True


def test_a_turn_that_ends_with_other_words_never_sends_the_early_check():
    async def go():
        run = _early_run(30.0)
        run.on_user_transcript("so maybe we could try something", True, 0.0)
        await asyncio.sleep(0.01)
        run.on_user_text("so maybe we could try something else with two pointers on it")
        _, task = run._addressed_now
        await asyncio.wait_for(task, 1.0)
        return len(run.d.conduct_chat.calls), run._addr_ctx

    calls, ctx = asyncio.run(go())
    assert calls == 1 and not ctx.get("early")       # the early one was cancelled in its debounce: it cost nothing


def test_the_same_final_twice_keeps_the_running_check():
    async def go():
        run = _early_run(0.0)
        run.on_user_transcript("so maybe we could try a sliding window over it", True, 0.0)
        first = run._early_addr
        run._final_parts = []                        # (the same words reported again as one final)
        run.on_user_transcript("so maybe we could try a sliding window over it", True, 0.0)
        await asyncio.sleep(0.01)
        return first is run._early_addr, len(run.d.conduct_chat.calls)

    same, calls = asyncio.run(go())
    assert same and calls == 1
