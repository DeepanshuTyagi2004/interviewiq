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
    for t in ("hmm let me think", "so if I take the first two digits", "wait, that double counts", "okay so maybe I start from the end"):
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
    assert time.monotonic() - t < 1.0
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
