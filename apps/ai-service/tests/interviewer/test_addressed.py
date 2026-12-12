import asyncio
import time

from app.interviewer.addressed import classify_by_rules, classify_by_model, lean, answers_checkin, AddressedState, is_hindi_self_talk
from app.interviewer.lines import LINES


def rules(text, last="Here's your first question. Give it a read.", reading=False, typing=False, armed=False, on_problem=True):
    return classify_by_rules(text, last_line=last, reading=reading, typing=typing, ask_armed=armed, on_problem=on_problem)


SILENT = ("thinking_aloud", "reading_problem")


def test_ask_button_and_quick_question_are_for_the_interviewer():
    assert rules("so the zero case", armed=True) == "to_interviewer"
    assert rules("quick question, can the string be empty") == "to_interviewer"


def test_reading_aloud_is_reading():
    assert rules("given a numeric string determine the number of ways", reading=True) == "reading_problem"


def test_answer_to_an_interviewer_question_is_for_the_interviewer():
    assert rules("I'd use a hash map", last="How would you store the counts?") == "to_interviewer"


def test_direct_requests_are_for_the_interviewer():
    for t in ("can you repeat that", "could you explain the second example", "is it okay if I use Java", "should I handle negatives", "sorry, what was that"):
        assert rules(t) == "to_interviewer", t


def test_self_talk_is_thinking():
    for t in ("hmm let me think", "so if I take the first two digits", "wait, that double counts", "okay so if I take the first digit and then the"):
        assert rules(t) == "thinking_aloud", t
    assert rules("now the loop over the string", typing=True) == "thinking_aloud"


def test_a_self_question_is_not_placed_by_rules():
    assert rules("and what could zero decode to?") is None


def test_lean():
    assert lean("what could zero decode to?", since_problem_s=20) == "unclear"  # a question never falls to silence
    assert lean("the string has digits only", since_problem_s=20, overlaps_problem=True) == "reading_problem"
    assert lean("the string has digits only", since_problem_s=200, overlaps_problem=True) == "unclear"      # late, or not the problem's words: a tie goes to the check-in
    assert lean("the string has digits only", since_problem_s=20) == "unclear"
    assert lean("hmm let me think about this", since_problem_s=200, on_problem=True) == "thinking_aloud"
    assert lean("hmm let me think about this", since_problem_s=200, on_problem=False) == "unclear"


def test_answers_checkin():
    for t in ("no, just thinking", "I'm working it out", "not for you", "thinking out loud", "myself"):
        assert answers_checkin(t) == "thinking", t
    for t in ("yes", "yeah, what does zero decode to?", "it was for you", "yes please"):
        assert answers_checkin(t) == "for_me", t


def test_pools_are_rich_and_never_echo():
    assert len(LINES["addressed:checkin"]) == 24
    assert len(LINES["addressed:nudge"]) == 16
    assert len(LINES["addressed:reading"]) == 12
    assert "Is that one for me, or are you thinking it through?" in LINES["addressed:checkin"]


def test_state_round_trips():
    s = AddressedState(checkin_used={"core-1"}, thinking_items=set(), reading_said={"core-1"}, checkin_at=12.0, checkin_item="core-1")
    assert AddressedState.from_dict(s.to_dict()) == s
    assert AddressedState.from_dict(None) == AddressedState(set(), set(), set())


def test_checkin_for_you_and_interrogative_lean():
    assert answers_checkin("nope, that was for you") == "for_me"
    assert answers_checkin("not for you") == "thinking"
    assert lean("so what does zero map to", since_problem_s=20) == "unclear"
    assert lean("the string has digits only", since_problem_s=20, overlaps_problem=True) == "reading_problem"


class Chat:
    def __init__(self, answer=None, delay=0.0, error=None):
        self.answer, self.delay, self.error, self.calls = answer, delay, error, []

    async def json(self, messages, schema_name, schema, max_tokens=3000):
        self.calls.append((messages, schema_name, max_tokens))
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.error:
            raise self.error
        return self.answer, {}


def run_model(chat, text="what could zero decode to?", since=20.0, **kw):
    return asyncio.run(classify_by_model(chat, last_line="Here's your first question.", text=text, phase="coding",
                                         problem_excerpt="Decode Ways ...", typing=False, recent=[], since_problem_s=since, **kw))


def test_model_answer_is_used():
    assert run_model(Chat({"addressed": "thinking_aloud", "confidence": 0.9})) == ("thinking_aloud", 0.9, "model")


def test_low_confidence_becomes_unclear():
    assert run_model(Chat({"addressed": "thinking_aloud", "confidence": 0.4}))[0] == "unclear"


def test_timeout_and_errors_fall_back_to_lean():
    t = time.monotonic()
    assert run_model(Chat({"addressed": "to_interviewer", "confidence": 1}, delay=3.0)) == ("unclear", 0.0, "fallback")
    assert time.monotonic() - t < 1.5                      # one budget of 1.2 s (ADDRESSED_TIMEOUT_S)
    assert run_model(Chat(error=RuntimeError("boom")), text="the input is digits", since=10, overlaps_problem=True) == ("reading_problem", 0.0, "fallback")
    assert run_model(Chat({"addressed": "banana", "confidence": 1}))[2] == "fallback"


# --- a real question is never silenced (final review of the addressed-to-interviewer feature) ------------------------------------------------

ASKS = ("I think I need a hint", "wait can I get a hint", "maybe I should just get a different problem", "hmm what is the time limit",
        "okay so can I use extra space", "uh is zero allowed", "I think I will use dp is that fine", "I have a doubt", "one doubt, can n be zero",
        "the output is an integer right", "actually can I switch to java", "I don't know", "also what is the format")


def test_no_ask_is_placed_as_talk_to_self_by_rules():
    for t in ASKS:
        assert rules(t) not in SILENT, t
        assert rules(t, typing=True) not in SILENT, t
        assert rules(t, reading=True) not in SILENT, t


def test_no_ask_falls_to_silence_when_the_model_is_not_asked():
    for t in ASKS:
        assert lean(t, since_problem_s=20, overlaps_problem=True, on_problem=True) == "unclear", t


def test_asks_while_typing_are_not_thinking_aloud():
    for t in ("give me a hint", "I am stuck", "is the input sorted", "can I assume the input is sorted"):
        assert rules(t, typing=True) not in SILENT, t


def test_a_question_inside_a_read_out_is_not_a_read_out():
    assert rules("given an array of integers nums, is the array sorted", reading=True) not in SILENT


def test_self_talk_only_counts_on_a_problem():
    assert rules("I'll ask one more, what is the team size", on_problem=False) not in SILENT
    assert rules("hmm let me think", on_problem=False) is None
    assert rules("now the loop over the string", typing=True, on_problem=False) is None


def test_a_wrapped_ask_in_a_read_out_still_does_not_hide_the_hint_or_a_change():
    assert rules("given a string of digits, can I get a hint", reading=True) == "to_interviewer"


def test_a_model_that_places_an_ask_as_talk_to_self_is_checked_in_on():
    for t in ("okay so can I use extra space", "one doubt, can n be zero"):
        assert run_model(Chat({"addressed": "thinking_aloud", "confidence": 0.95}), text=t)[0] == "unclear", t
        assert run_model(Chat({"addressed": "reading_problem", "confidence": 0.95}), text=t)[0] == "unclear", t
    assert run_model(Chat({"addressed": "thinking_aloud", "confidence": 0.95}), text="and what could zero decode to?")[0] == "thinking_aloud"


def test_answers_to_the_checkin_that_carry_a_question_are_for_me():
    for t in ("no, can you give me a hint", "no I mean what does zero decode to", "no that was a question", "I was thinking can the string be empty",
              "nope, sorry, is n up to ten to the five"):
        assert answers_checkin(t) == "for_me", t
    assert answers_checkin("no, just thinking about the loop") == "thinking"


def test_the_ask_button_beats_everything():
    assert rules("hmm let me think", armed=True, typing=True) == "to_interviewer"


# ---- follow-up wave (2026-10-20): ask cues while typing, wh-asks inside a read-out, direct-only invitations

TYPED_ASKS = ("is the input sorted", "can I assume the input is sorted", "one doubt, can n be zero", "actually can I switch to java")
READ_ALOUD_WH = ("given a string s containing only digits what does zero decode to",
                 "s contains only digits and may contain leading zeros, so what is the length",
                 "given a string of digits, tell me the constraints",
                 "given a string s containing only digits and may contain leading zeros, what about zero")


def test_asks_typed_while_coding_go_to_the_model_never_to_narration():
    for t in TYPED_ASKS:
        assert rules(t, typing=True) is None, t
    assert rules("now the loop over the string", typing=True) == "thinking_aloud"      # no ask cue: narration while typing


def test_a_wh_ask_inside_a_read_out_is_not_reading_problem():
    for t in READ_ALOUD_WH:
        assert rules(t, reading=True) != "reading_problem", t


def test_pure_read_outs_stay_reading_problem():
    for t in ("given a numeric string determine the number of ways", "s contains only digits and may contain leading zeros",
              "given an array of integers nums and an integer target, return indices of the two numbers"):
        assert rules(t, reading=True) == "reading_problem", t


def test_invites_match_the_put_up_and_intro_lines_and_the_inviting_nudges():
    from app.interviewer.addressed import INVITES, is_invite
    from app.interviewer.lines import _INTRO
    from app.interviewer.plan import PROBLEM_INTRO
    assert all(is_invite(x.format(o="first")) for x in _INTRO) and is_invite(PROBLEM_INTRO)
    inviting = [x for x in LINES["addressed:nudge"] if is_invite(x)]
    assert "Let me know if you'd like me to weigh in." in inviting and "Just say if you want me to jump in." in inviting
    for x in ("let me know", "tell me if", "say if you", "just say", "feel free to ask", "if you'd like me to", "when you're ready",
              "whenever you are ready", "whenever you want me", "I'm here if you need", "ask me anything"):
        assert INVITES.search(x), x
    for x in LINES["addressed:checkin"]:
        assert not is_invite(x), x            # a check-in never turns direct-only on
    assert not is_invite("Take your time.") and not is_invite("Walk me through your approach.")


def test_direct_only_items_round_trip_and_old_checkpoints_load_empty():
    s = AddressedState(direct_only_items={"slot-1"})
    assert AddressedState.from_dict(s.to_dict()).direct_only_items == {"slot-1"}
    assert AddressedState.from_dict({"checkin_used": ["x"]}).direct_only_items == set()


def test_direct_ask_cue_covers_requests_and_complaints():
    from app.interviewer.addressed import has_direct_ask_cue
    for t in ("explain example two", "repeat that please", "one more time please", "I want to use python for this", "I would prefer to code in java",
              "the second example, I do not get it", "I'd like to use a hash map", "I don't get the second example", "I didn't get that"):
        assert has_direct_ask_cue(t), t
    assert not has_direct_ask_cue("now the loop over the string")
    assert not has_direct_ask_cue("hmm let me think about the edge cases")


def test_classify_by_model_keeps_the_raw_label_below_the_threshold():
    raw = {}
    assert run_model(Chat({"addressed": "to_interviewer", "confidence": 0.3}), text="the second example", raw=raw)[0] == "unclear"
    assert raw["label"] == "to_interviewer"


# Romanised-Hindi self-talk after an interviewer question (audit 2026-12-10, 03bc5a6f seq 25, 79-80). The word list is a heuristic: every case is a sentence from
# that transcript (or a written negative), run offline against `classify_by_rules` with the interviewer's last line a question.
HINDI_QUESTION = "What is the first thing you would do with this example?"
HINDI_ASIDES = (
    "Theek hai, toh kya batana hai ismein?",
    "Aur woh bhi likhna padega. Include wagairah.",
    "Isko chahiye kya? Three four kya hai?",
    "aur end ka bhaiya",
    "Okay, iske baad teri hui hai.",
    "2 pe 1 start hui hai aur 1 end hui hai 5 pe.",
    "Exclusive disk ka theek hai.",
    "Theek hai, ye bhi reh gaya. What is?",
    "Constraints wagairah dekh rahenge, ruk jao, poochh do.",
    "3 bars utha sakte hain to isne pehle ye utha liya",
    "To agar iska solution likhna padega kya bhai?",
    "Isme murmuring detection bhi laga raha hai ki banda bolta hai 50% ko hota hai. Par vo interview se pooch nahi raha hai, vo apne man mein bol raha hai.",
    "Hmm running on the CPU. Ye question ka answer utha raha hai. Question ka answer 18",
)
HINDI_NOT_ASIDES = (
    "Aapne itna sab bola, toh usmein koi response nahi aayega.",          # "aap": said to the interviewer
    "Aap bata sakte ho kya constraints hain?",
    "Sir, kya yeh sorted hai?",
    "Siddharth, kya yeh sorted hai?",                                      # the interviewer's name
    "Mujhe hint chahiye bhai",                                             # a request (hint)
    "Thik hai. So what are the constraints for this problem?",             # an English question
    "So we support the task started time zero and till time one inclusive and time two they start and run till time five. Kya?",
    "Okay, what is that? Uh, hi, so in what phase will the interview end?",
    "Fuck it bhai",                                                        # too few Hindi words: left to the old rules
    "Can you give me a hint?",
    "Okay so I will use a hashmap and then scan once.",
)


def hindi_rules(text):
    return classify_by_rules(text, last_line=HINDI_QUESTION, reading=False, typing=False, ask_armed=False, interviewer_name="Siddharth Menon")


def test_mostly_hindi_muttering_after_a_question_is_thinking_aloud_not_an_answer():
    for t in HINDI_ASIDES:
        assert hindi_rules(t) == "thinking_aloud", t


def test_hindi_that_addresses_the_interviewer_or_asks_in_english_is_not_placed_as_thinking_aloud():
    for t in HINDI_NOT_ASIDES:
        assert hindi_rules(t) != "thinking_aloud", t


# Hindi with an English tail (live round 03bc5a6f, transcript seq numbers in the comments): self-directed English filler neither dilutes the Hindi share nor is an ask.
HINDI_WITH_TAIL = (
    "Usko bolna chahie. Okay okay that's fine.",                          # 41
    "Constraints wagairah dekh rahenge, ruk jao, poochh do.",             # 36
    "2, 1 and 5. Task to start at time 0 until the 1 is closed. Theek hai, toh kya batana hai ismein?",   # 16
    "Aur woh bhi likhna padega. Include wagairah.",                       # 20
    "ID start aur time kis time pe start hui na?",                        # 26
    "aur end ka bhaiya",                                                  # 29
    "Okay, iske baad teri hui hai.",                                      # 32
    "Theek hai, common intersection allocation hai, nice.",               # 48
    "To agar iska solution likhna padega kya bhai?",                      # 49: a Hindi question with no address word, not following their question in content
    "That is crazy bhai, drawing mode to bahut hi crazy hai.",            # 64
    "Isko chahiye kya? Three four kya hai?",                              # 79
    "Hmm running on the CPU. Ye question ka answer utha raha hai. Question ka answer 18",   # 83
    "Hindi gaali sunta hai kya bhai ye? Ruk gaya waise by guess, nahi chal raha.",           # 132
    "Usko bolna chahie. Right. Hmm. Yeah, not an issue.",
)
ADDRESSED_COUNTER = (
    "Thik hai. So what are the constraints for this problem?",            # 37
    "Okay, what is that? Uh, hi, so in what phase will the interview end?",   # 51
    "Are you going to answer my question?",                               # 59
    "I'm asking how will this interview end like What are the things that will mark this intuition?",   # 61
    "Okay, we just have to find the overlapping subintervals in this question, that's nothing crazy. Can move to the next question?",   # 69
    "We can use recursion on this, right? So let's say we point two pointers, one at zeroth index and one at the last index.",          # 108
    "Usko bolna chahie. Okay, can you tell me the constraints?",          # an English ask after the Hindi is still an ask
    "Usko bolna chahie. I will use a hashmap and then scan once.",        # an English statement to them is not filler
    "Aap bata sakte ho kya? Okay okay that's fine.",                      # aap in a request
    "Aapne itna sab bola, toh usmein koi response nahi aayega.",          # 22: "aap" is kept as addressed (existing rule; an extra check-in is cheaper than a missed question)
)


def test_hindi_with_an_english_filler_tail_is_still_self_talk_and_not_answered():
    for t in HINDI_WITH_TAIL:
        assert is_hindi_self_talk(t), t
        assert hindi_rules(t) == "thinking_aloud", t


def test_an_english_sentence_that_asks_or_tells_keeps_the_turn_addressed():
    for t in ADDRESSED_COUNTER:
        assert not is_hindi_self_talk(t), t
        assert hindi_rules(t) != "thinking_aloud", t


def test_filler_tokens_do_not_dilute_the_hindi_share_and_do_not_count_as_hindi():
    from app.interviewer.addressed import _hindi_share
    assert _hindi_share("Usko bolna chahie. Okay okay that's fine.") == _hindi_share("Usko bolna chahie.")
    assert _hindi_share("okay right hmm")[1] == 0


def test_a_hindi_question_with_no_address_word_is_muttering_unless_it_answers_the_interviewers_question_in_content():
    q = "To agar iska solution likhna padega kya bhai?"
    assert is_hindi_self_talk(q, last_line="Do you have any questions about the constraints?")
    assert not is_hindi_self_talk("Constraints wagairah dekh rahenge, ruk jao.", last_line="Do you have any questions about the constraints?")
    assert is_hindi_self_talk("Constraints wagairah dekh rahenge, ruk jao.", last_line="So how would you scan the array?")


# ------------------------------------------------------------ audit 2026-12-12, section 2: answer window, workspace, self-talk shape, Hindi asks, the one model check
from types import SimpleNamespace

from app.interviewer.addressed import (ADDRESSED_PROMPT_VERSION, ADDRESSED_TIMEOUT_S, AddressedTuning, _messages, apply_volume, is_hindi_ask,
                                       is_question_shaped, is_self_talk, repeats)

Q = "How would you store the counts?"


def placed(text, **kw):
    base = dict(last_line=Q, reading=False, typing=False, ask_armed=False)
    return classify_by_rules(text, **{**base, **kw})


def test_an_answer_counts_only_inside_the_answer_window():
    assert placed("I'd use a hash map", answer_window=True) == "to_interviewer"
    assert placed("I'd use a hash map", answer_window=None) == "to_interviewer"            # the caller does not know when it was asked: the old rule
    assert placed("so the loop starts from the second element", answer_window=False) is None      # long after the question: not its answer by rule, the model decides
    assert placed("now the loop over the string", answer_window=False, typing=True) == "thinking_aloud"   # and narration while typing is narration again


def test_short_answers_inside_the_window_are_answers_and_outside_it_are_never_silenced_by_rule():
    for t in ("yes", "no", "n log n", "haan", "two pointers"):
        assert placed(t, answer_window=True) == "to_interviewer", t
        assert placed(t, answer_window=False) not in SILENT, t


def test_words_that_share_the_questions_content_answer_it_outside_the_window_unless_typing():
    assert placed("I would store the counts in a dictionary", answer_window=False) == "to_interviewer"
    assert placed("the counts go here in this dictionary", answer_window=False, typing=True) == "thinking_aloud"
    assert placed("the array has five elements in it", answer_window=False) is None       # shares nothing with the question


def test_a_quiet_reply_right_after_a_question_is_an_answer_and_quiet_talk_later_is_not():
    assert placed("n log n I think", volume="quiet", answer_window=True) == "to_interviewer"
    assert placed("n log n I think", volume="quiet", answer_window=False) == "thinking_aloud"
    assert placed("is n log n fine", volume="quiet", answer_window=False) not in SILENT         # a quiet question is never placed by the quiet rule
    assert placed("kya array sorted hai", volume="quiet", answer_window=False, last_line="") is None   # nor a quiet Hindi ask


def test_the_answer_window_state():
    tune = AddressedTuning()
    st = AddressedState()
    assert st.answer_window(100.0, tune) is None                       # no question heard yet (or an old checkpoint): unknown
    st.note_interviewer_line(True, 100.0)
    assert st.answer_window(110.0, tune) is True                       # soon after the question
    assert st.answer_window(150.0, tune) is True                       # the first thing said after it, within the longer bound
    assert st.answer_window(100.0 + tune.answer_first_turn_s + 1, tune) is False
    assert st.answer_window(150.0, tune, code_changing=True) is False  # they went back to the code: the late first turn is narration
    assert st.answer_window(110.0, tune, code_changing=True) is True   # (soon after the question an answer is an answer, typing or not)
    st.note_candidate_turn("thinking_aloud", "Hmm", 105.0)             # a filler does not use up "the first thing said"
    assert st.answer_window(150.0, tune) is True
    st.note_candidate_turn(None, "so the loop starts at one", 112.0)   # a turn that was not an answer does
    assert st.answer_window(150.0, tune) is False and st.answer_window(118.0, tune) is True
    st.note_candidate_turn("to_interviewer", "a hash map", 119.0)      # answered: more of the answer may follow for a short while, then it is over
    assert st.answer_window(130.0, tune) is True and st.answer_window(150.0, tune) is False
    st.note_candidate_turn("to_interviewer", "keyed by the character", 130.0)      # the first answer anchors the window: later ones never stretch it
    assert st.answer_at == 119.0 and st.answer_window(145.0, tune) is False
    st.note_interviewer_line(False, 160.0)                             # a line that asks nothing closes it
    assert st.answer_window(161.0, tune) is None and st.question_at is None
    st.note_interviewer_line(True, 170.0)                              # a new question starts clean
    assert st.answer_at is None and st.question_turns == 0 and st.answer_window(171.0, tune) is True
    assert AddressedState().answer_window(5.0) is None                 # the tuning is optional


def test_self_talk_openers_are_fillers_and_fragments_only():
    for t in ("hmm let me think", "wait, that double counts", "um so the index", "so if I take the first two digits", "okay so if I take the first digit and then the",
              "I will try the brute force and", "maybe I", "Okay, so if I do this", "So, if I sort it"):
        assert is_self_talk(t), t
        assert placed(t, last_line="") == "thinking_aloud", t
    for t in ("okay so my approach is to use a hash map", "I'll use a hash map", "I think I will use dp", "okay so maybe I start from the end",
              "so if I sort it first then I can use two pointers", "if the array is empty, we return zero"):
        assert not is_self_talk(t), t
        assert placed(t, last_line="") is None, t                     # a whole sentence told to the interviewer: the model decides, never silence by rule
    assert lean("okay so my approach is to use a hash map", since_problem_s=200, on_problem=True) == "unclear"


def test_the_coding_round_rules_need_a_workspace_in_use():
    # A behavioural or hiring-manager question (a problem slot with no workspace): no answer is lost to the self-talk opener, the typing or the quiet rule.
    for kw in (dict(), dict(typing=True), dict(volume="quiet")):
        assert placed("I will tell you about my internship project and", last_line="", workspace=False, **kw) is None, kw
        assert placed("I will tell you about my internship project and", last_line="", workspace=True, **kw) == "thinking_aloud", kw
    assert placed("so if I take that feedback", last_line="", workspace=False) is None
    assert placed("Hmm", last_line="", workspace=False) == "thinking_aloud"            # a thinking noise is still nobody's, in any part
    assert placed("hmm let me think", last_line="", on_problem=False, workspace=False) is None      # outside a problem nothing changed


HINDI_ASKS = (
    "kya main extra space use kar sakta hoon",
    "main extra space use kar sakta hoon kya",
    "kya array sorted hai",
    "accha kya yeh sorted hai",
    "kya input empty ho sakta hai?",
    "toh kya hum sort kar sakte hain pehle",
    "aap repeat kar sakte hain",
    "yeh sahi hai na?",
)
HINDI_STILL_MUTTERING = (
    "Theek hai, toh kya batana hai ismein?",               # "kya" opens the speaker's own deliberation
    "kya karna hai isme",
    "Isko chahiye kya? Three four kya hai?",               # a particle at the end of muttering
    "To agar iska solution likhna padega kya bhai?",
    "3 bars utha sakte hain to isne pehle ye utha liya",   # "sakte hain" with no question in it
)


def test_a_hindi_ask_goes_to_the_model_instead_of_being_silenced_by_the_word_list():
    for t in HINDI_ASKS:
        assert is_hindi_ask(t), t
        assert not is_hindi_self_talk(t), t
        for typing in (False, True):
            assert placed(t, last_line="", typing=typing) is None, t       # typing or not: the model and the gate decide
        assert placed(t, answer_window=True) == "to_interviewer", t        # and straight after a question it is the answer


def test_hindi_muttering_with_a_particle_is_still_muttering():
    for t in HINDI_STILL_MUTTERING:
        assert not is_hindi_ask(t), t
        assert is_hindi_self_talk(t), t
        assert placed(t, answer_window=True) == "thinking_aloud", t
    assert not is_hindi_ask("can I use extra space") and not is_hindi_ask("hmm okay")     # English is the English rules' business


def test_question_shaped_and_repeats():
    for t in ("what could zero decode to", "is zero allowed", "To agar iska solution likhna padega kya bhai?", "kya array sorted hai"):
        assert is_question_shaped(t), t
    for t in ("so the loop starts at one", "Usko bolna chahie. Okay okay that's fine.", "hmm"):
        assert not is_question_shaped(t), t
    assert repeats("what could zero decode to", "What could zero decode to?")
    assert repeats("so what does the zero decode to here", "and what could zero decode to")
    assert not repeats("the loop starts at one", "what could zero decode to")
    assert not repeats("hmm", "what could zero decode to") and not repeats("", "x")


def test_the_model_is_told_about_the_question_and_the_code():
    facts = _messages(last_line=Q, text="a hash map", phase="coding", problem_excerpt="", typing=True, recent=[], since_question_s=42.4, question_answered=False)[1]["content"]
    assert "Seconds since the interviewer last asked a question: 42" in facts and "already answered that question: no" in facts
    assert "code is changing right now: yes" in facts
    bare = _messages(last_line="", text="x", phase="coding", problem_excerpt="", typing=False, recent=[])[1]["content"]
    assert "Seconds since" not in bare and "already answered" not in bare
    assert ADDRESSED_PROMPT_VERSION == "a2" and ADDRESSED_TIMEOUT_S == 1.2


def test_a_failed_check_is_silent_while_code_is_changing_and_unclear_otherwise():
    class Down:
        async def json(self, *a, **k):
            raise RuntimeError("down")

    def model(text, **kw):
        return asyncio.run(classify_by_model(Down(), last_line="", text=text, phase="coding", problem_excerpt="", typing=False, recent=[], since_problem_s=200, **kw))

    assert model("and what should this return", code_changing=True) == ("thinking_aloud", 0.0, "fallback")     # never an interruption of typing (it stays owed: the run)
    assert model("so this goes into the map", code_changing=True)[0] == "thinking_aloud"
    assert model("can you give me a hint", code_changing=True)[0] == "unclear"          # a plain request is never silenced
    assert model("and what should this return", code_changing=False)[0] == "unclear"    # the gate replies to a failed check's unclear
    assert model("so this goes into the map", code_changing=False)[0] == "unclear"
    assert model("and what should this return")[0] == "unclear"                         # unknown: the old lean


def test_a_model_that_places_a_hindi_ask_as_muttering_is_not_obeyed():
    out = asyncio.run(classify_by_model(Chat({"addressed": "thinking_aloud", "confidence": 0.95}), last_line="", text="kya array sorted hai", phase="coding",
                                        problem_excerpt="", typing=False, recent=[], since_problem_s=200))
    assert out[0] == "unclear" and out[2] == "model"


def test_the_volume_is_applied_to_an_unclear_answer_only():
    assert apply_volume("unclear", "so this goes into the map", "quiet") == "thinking_aloud"
    assert apply_volume("unclear", "what goes into the map", "quiet") == "unclear"
    assert apply_volume("unclear", "what goes into the map", "loud") == "to_interviewer"
    assert apply_volume("unclear", "so this goes into the map", "loud") == "unclear"
    assert apply_volume("to_interviewer", "so this goes into the map", "quiet") == "to_interviewer"
    assert apply_volume("thinking_aloud", "what goes into the map", "loud") == "thinking_aloud"
    assert apply_volume("unclear", "so this goes into the map", None) == "unclear"


def test_the_new_state_round_trips_and_an_old_checkpoint_loads_clean():
    st = AddressedState(checkin_used={"a"}, checkin_last_at=50.0, question_at=60.0, answer_at=70.0, question_turns=2,
                        silenced_ask={"text": "kya array sorted hai", "at": 80.0, "item_id": "a"})
    back = AddressedState.from_dict(st.to_dict())
    assert back == st and back.silenced_ask is not st.silenced_ask
    old = AddressedState.from_dict({"checkin_used": ["a"], "checkin_at": None})
    assert old.checkin_last_at is None and old.question_at is None and old.question_turns == 0 and old.silenced_ask is None
    assert AddressedState.from_dict({"silenced_ask": {"at": 3}}).silenced_ask is None     # no words: nothing to answer


def test_tuning_reads_the_settings():
    s = SimpleNamespace(addressed_answer_window_seconds=5.0, addressed_answer_first_turn_seconds=9.0, addressed_timeout_seconds=2.0,
                        addressed_checkin_every_seconds=0.0, addressed_silenced_ask_quiet_seconds=3.0, addressed_early_debounce_seconds=0.4)
    assert AddressedTuning.from_settings(s) == AddressedTuning(5.0, 9.0, 2.0, 0.0, 3.0, 0.4)
    assert AddressedTuning().early_debounce_s == 0.0 and AddressedTuning().timeout_s == ADDRESSED_TIMEOUT_S
