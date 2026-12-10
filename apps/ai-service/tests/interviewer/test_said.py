"""What the interviewer already said: the same thing is not said again, the same thing put differently is."""
from app.interviewer.guard import NEUTRAL_LINE
from app.interviewer.said import NEUTRAL_LINES, SaidTracker

ASK = "Can you walk me through how you would approach this?"


def tracker(*sentences, turn="1"):
    said = SaidTracker()
    for s in sentences:
        said.add(s, turn)
    return said


def test_the_same_sentence_is_a_repeat_whatever_its_case_or_punctuation():
    said = tracker(ASK)
    assert said.repeat_of(ASK) == ASK
    assert said.repeat_of("can you walk me through how you would approach this") == ASK


def test_a_near_duplicate_is_a_repeat():
    assert tracker(ASK).repeat_of("Can you walk me through how you would approach this one?") == ASK


def test_the_same_thing_put_differently_is_not():
    said = tracker(ASK)
    assert said.repeat_of("How would you go about solving this, step by step?") is None
    assert said.repeat_of("Talk me through your thinking before you write any code.") is None


def test_a_similar_question_about_something_else_is_not():
    said = tracker("What is the time complexity of this solution?")
    assert said.repeat_of("What is the space complexity of this solution?") is None


def test_short_acknowledgements_are_never_a_repeat():
    said = tracker("Got it.", "Right, okay.")
    assert said.repeat_of("Got it.") is None and said.repeat_of("Right, okay.") is None


def test_it_remembers_the_whole_interview_not_a_window():
    said = tracker(ASK)
    for i in range(200):
        said.add(f"Question number {i} is about a completely different part of the work.", str(i + 2))
    assert said.repeat_of(ASK) == ASK


def test_an_interrupted_turn_may_be_said_again():
    said = tracker(ASK, "Take your time with it, there is no rush at all.", turn="3")
    said.add("A sentence from an earlier turn that was heard in full.", "2")
    said.forget("3")
    assert said.repeat_of(ASK) is None
    assert said.repeat_of("A sentence from an earlier turn that was heard in full.") is not None


def test_a_resumed_interview_remembers_what_was_said_before_the_crash():
    said = SaidTracker()
    said.seed([f"{ASK} Take your time with it, there is no rush at all."])
    assert said.repeat_of(ASK) == ASK
    assert said.repeat_of("Take your time with it, there is no rush at all.") is not None


def test_the_fallback_line_rotates_and_starts_with_the_original():
    said = SaidTracker()
    lines = [said.neutral() for _ in range(len(NEUTRAL_LINES) + 1)]
    assert lines[0] == NEUTRAL_LINE and lines[0] == lines[-1]
    assert all(a != b for a, b in zip(lines, lines[1:]))


def test_the_fallback_line_never_asks_what_they_think_about_nothing():
    assert all("what do you think" not in line.lower() for line in NEUTRAL_LINES)


def test_the_line_that_puts_a_problem_up_is_said_the_same_way_every_time_and_is_never_a_repeat():
    said = SaidTracker()
    first = "Here's your first question. Give it a read, and let me know if you have any questions."
    said.add(first, "1")
    assert said.repeat_of("Here's your second question. Give it a read, and let me know if you have any questions.") is None
    assert said.repeat_of(first) is None
    said.add("Take your time with it, there is no rush at all.", "2")
    assert said.repeat_of("Take your time with it, there is no rush at all.") is not None


def test_a_cut_off_turn_keeps_only_what_was_heard():
    said = SaidTracker()
    said.add("While you do, let me tell you how this round will run.", "6")
    said.add("It's a forty-five minute round with two problems.", "6")
    said.add("Does that sound good to you?", "6")
    said.keep_only("6", "While you do, let me tell you how this round will run. It's a forty-five minute")
    assert said.repeat_of("Does that sound good to you?") is None                         # never heard: may be said
    assert said.repeat_of("While you do, let me tell you how this round will run.") is not None   # heard: a repeat


def test_a_sentence_close_to_a_style_example_of_the_prompt_counts_as_a_repeat_even_the_first_time():
    from app.interviewer.prompts import STYLE_EXAMPLES

    tracker = SaidTracker()
    example = next(x for x in STYLE_EXAMPLES if len(x.split()) >= 6 and x.endswith("?"))
    assert tracker.repeat_of(example) == example
    near = example.replace("?", " at some point?")
    assert tracker.repeat_of(near) is not None
    assert tracker.repeat_of("Which of the two tables did the nightly job read from?") is None


def test_the_neutral_line_after_a_candidate_announces_their_next_step_is_sure_go_ahead_once_per_few_turns_otherwise_silence():
    """b1 struggler: the candidate said "Let me trace it on minus one, zero, ..." and heard "Could you say a bit more about that?"."""
    said = SaidTracker()
    announce = "Let me trace it on minus one, zero, one, two."
    assert said.neutral(announce) == "Sure, go ahead."
    assert said.neutral(announce) is None
    said.add("A line that is long enough to count as a turn.", "t1")
    said.add("Another line that is long enough to count too.", "t2")
    assert said.neutral(announce) is None
    said.add("A third line that is long enough to count here.", "t3")
    assert said.neutral(announce) == "Sure, go ahead."
    assert SaidTracker().neutral("I think it is n squared.") == NEUTRAL_LINE


def test_the_fill_for_a_candidate_question_is_a_question_line_and_never_repeats_back_to_back():
    import random
    from app.interviewer.lines import LINES, LinePicker
    said = SaidTracker()
    rotated = [said.neutral("What does it return?") for _ in range(len(LINES["neutral:question"]) + 1)]
    assert all(x in LINES["neutral:question"] for x in rotated) and all(a != b for a, b in zip(rotated, rotated[1:]))
    assert said.neutral("I think n squared.") in LINES["neutral"]                       # a statement keeps the neutral pool
    said.lines = LinePicker(random.Random(3))
    drawn = [said.neutral("Can I use Python? Okay.") for _ in range(12)]
    assert all(x in LINES["neutral:question"] for x in drawn) and all(a != b for a, b in zip(drawn, drawn[1:]))
