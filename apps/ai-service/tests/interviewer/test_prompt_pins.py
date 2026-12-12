"""The talker's split request layout (audit C5, 2026-12-12; invariant 46): a problem's notes are pinned once and stay byte-identical while it is
current, and the candidate's code is sent only while it changes. The same discipline as the director's cacheable prefix (invariant 37)."""
import asyncio

from app.interviewer.pins import PromptPins
from app.interviewer.prompts import CODE_UNCHANGED_NOTE, DATA_NOT_INSTRUCTIONS, ITEM_NOTES_HEAD, item_details, item_live, item_static
from app.interviewer.run import HISTORY_DROP, HISTORY_TRIM_AT
from tests.interviewer.fakes import say, state_of
from tests.interviewer.fixtures import blueprint
from tests.interviewer.test_run import make, speak


# ---------------------------------------------------------------- the pins themselves

def _h(n, start=0):
    return [{"role": "user" if i % 2 == 0 else "assistant", "content": f"m{i}"} for i in range(start, start + n)]


def test_a_pin_sits_where_it_was_added_and_later_messages_only_append():
    pins = PromptPins()
    pins.add("item:core-1", "NOTES", 2)
    first = pins.merge(_h(2))
    later = pins.merge(_h(6))
    assert [m["content"] for m in first] == ["m0", "m1", "NOTES"]
    assert later[:len(first)] == first and [m["content"] for m in later[3:]] == ["m2", "m3", "m4", "m5"]
    assert later[2] == {"role": "system", "content": "NOTES"}


def test_trimming_the_history_in_a_block_keeps_a_pin_against_the_same_messages_or_drops_it_with_them():
    pins = PromptPins()
    pins.add("old", "OLD", 1)
    pins.add("item:core-1", "NOTES", 4)
    pins.trimmed(2)                                             # m0 and m1 are gone, and the pin that sat after m0 with them
    merged = pins.merge(_h(6, start=2))
    assert [m["content"] for m in merged] == ["m2", "m3", "NOTES", "m4", "m5", "m6", "m7"]
    assert pins.get("old") is None and pins.get("item:core-1") is not None


def test_a_swap_changes_one_request_only_and_a_drop_removes_the_pin():
    pins = PromptPins()
    pins.add("item:core-1", "NOTES", 0)
    assert pins.merge(_h(1), {"item:core-1": "SHORT"})[0]["content"] == "SHORT"
    assert pins.merge(_h(1))[0]["content"] == "NOTES"
    assert pins.drop(lambda p: p.key != "item:core-1") == 1 and pins.merge(_h(1)) == _h(1)


# ---------------------------------------------------------------- the split of the item's notes

def _slot_item(bp, **extra):
    slot = bp["slots"][0]
    return {"item_id": slot["slot_id"], "internal_id": slot["slot_id"], "kind": "slot", "phase": "core", "slot_id": slot["slot_id"],
            "hint_step": 0, "minutes_left": 12, "problem_on_screen": True, **extra}, slot


def test_the_notes_message_does_not_change_with_anything_that_moves_during_a_problem():
    bp = blueprint()
    item, _ = _slot_item(bp)
    base = item_static(bp, item)
    assert base.startswith(ITEM_NOTES_HEAD.format(id=item["item_id"]))
    for moved in ({"hint_step": 2}, {"minutes_left": 1}, {"turns": 9}, {"problem_on_screen": False}, {"asked": ["x"]}):
        assert item_static(bp, {**item, **moved}) == base
    assert "(given)" not in base and "Hint ladder" in base


def test_what_moves_is_in_the_per_turn_block_which_points_at_the_notes_and_says_which_hints_were_given():
    bp = blueprint()
    item, slot = _slot_item(bp, hint_step=1)
    live = item_live(bp, item)
    assert f'"## Notes for {item["item_id"]}"' in live and "given so far: step 1" in live and "the next is step 2" in live
    assert "no step given yet" in item_live(bp, {**item, "hint_step": 0})
    hidden = item_live(bp, {**item, "hide_ladder": True})
    assert "Hint ladder" not in hidden and "Hint ladder" not in (item_static(bp, {**item, "hide_ladder": True}) or "")


def test_the_two_halves_carry_what_the_single_block_carried():
    bp = blueprint()
    item, slot = _slot_item(bp, hint_step=1)
    whole = item_details(bp, item)
    both = item_static(bp, item) + "\n" + item_live(bp, item)
    for line in whole.splitlines():
        text = line.replace(" (given)", "").strip()
        if text:
            assert text in both, line


def test_an_item_that_is_no_problem_has_no_notes_message():
    bp = blueprint()
    assert item_static(bp, {"item_id": "greeting", "kind": "phase", "phase": "greeting"}) is None


# ---------------------------------------------------------------- the run: prefix stability, as for the director

async def _on_problem(turns, **extra):
    run, deps, clock = make(turns, talker_layout="split", **extra)
    await run.start(None)
    c = run.conductor
    while c.current().item_id != "core-1":
        c.current().turns = 5
        c.next_item("t")
    deps.workspace.cards["core-1"] = {"sections": []}
    return run, deps, clock


def _notes(messages):
    return [m for m in messages[1:] if m["role"] == "system" and m["content"].startswith("## Notes for ")]


def test_on_one_problem_each_request_starts_with_the_one_before_it_up_to_its_state_and_the_notes_are_sent_once():
    async def go():
        run, deps, _ = await _on_problem([say("Take your time."), say("Go on."), say("What is the complexity?")])
        await speak(run, "let me think about the approach")
        await speak(run, "I would use a hash map here")
        await speak(run, "then one pass over the array")
        return run, deps.talker_chat.calls

    run, calls = asyncio.run(go())
    assert len(calls) == 3
    assert all(c[0] == {"role": "system", "content": run.prefix} for c in calls) and DATA_NOT_INSTRUCTIONS in run.prefix
    for earlier, later in zip(calls, calls[1:]):
        until_state = earlier[:-2]
        assert later[:len(until_state)] == until_state                       # byte for byte: the provider's cache covers it
        assert len(later) > len(earlier)
    for call in calls:
        notes = _notes(call)
        assert len(notes) == 1 and notes[0] == _notes(calls[0])[0]             # one notes message, identical on every turn
        state = state_of(call)
        assert "Hint ladder (" not in state and "Playbook" not in state and "## Notes for problem-1" in state   # the state only points at them
    assert "Hint ladder" in _notes(calls[0])[0]["content"]


def test_a_given_hint_changes_the_state_line_and_never_the_notes():
    async def go():
        run, deps, _ = await _on_problem([say("Take your time."), say("Go on.")])
        await speak(run, "let me think about the approach")
        run.conductor.current().hint_step = 1
        await speak(run, "I am stuck")
        return deps.talker_chat.calls

    first, second = asyncio.run(go())
    assert _notes(first) == _notes(second)
    assert "no step given yet" in state_of(first) and "given so far: step 1" in state_of(second)


def test_the_legacy_layout_keeps_the_notes_in_the_state_and_pins_nothing():
    async def go():
        run, deps, _ = make([say("Take your time."), say("Go on.")])
        await run.start(None)
        c = run.conductor
        while c.current().item_id != "core-1":
            c.current().turns = 5
            c.next_item("t")
        deps.workspace.cards["core-1"] = {"sections": []}
        await speak(run, "let me think")
        await speak(run, "a hash map")
        return deps.talker_chat.calls

    calls = asyncio.run(go())
    assert all(not _notes(c) for c in calls) and all("Hint ladder" in state_of(c) for c in calls)


def test_another_problem_replaces_the_notes_so_only_the_current_ones_are_in_the_conversation():
    async def go():
        run, deps, _ = await _on_problem([say("Take your time."), say("Here is the next one.")])
        await speak(run, "let me think about the approach")
        c = run.conductor
        c.current().turns = 5
        c.next_item("t")
        while c.current().kind != "slot":
            c.current().turns = 5
            c.next_item("t")
        deps.workspace.cards[c.current().item_id] = {"sections": []}
        await speak(run, "okay")
        return [x for x in deps.talker_chat.calls if "## Current item" in x[-2]["content"]]

    first, second = asyncio.run(go())[:2]
    assert [m["content"].splitlines()[0] for m in _notes(first)] == [ITEM_NOTES_HEAD.format(id="problem-1")]
    assert [m["content"].splitlines()[0] for m in _notes(second)] == [ITEM_NOTES_HEAD.format(id="problem-2")]


def test_a_turn_that_keeps_the_problem_reads_the_notes_without_the_ladder_and_the_pinned_copy_is_untouched():
    async def go():
        run, deps, _ = await _on_problem([])
        view = run._view([], None)
        full = run._talker_request(view, 1, proactive=False)
        kept = run._talker_request({**view, "item": {**view["item"], "hide_ladder": True}}, 2, proactive=False)
        again = run._talker_request(view, 3, proactive=False)
        return full, kept, again

    full, kept, again = asyncio.run(go())
    assert "Hint ladder" in _notes(full)[0]["content"] and "Hint ladder" not in _notes(kept)[0]["content"] and "Hint ladder" not in state_of(kept)
    assert _notes(again) == _notes(full)


def test_a_block_trim_of_the_history_leaves_the_notes_against_the_same_messages():
    async def go():
        n = HISTORY_TRIM_AT + HISTORY_DROP
        run, deps, _ = await _on_problem([say(f"Reply {i}.") for i in range(n)])
        for i in range(n):
            await speak(run, f"thought number {i} about the approach")
        return deps.talker_chat.calls

    calls = [c for c in asyncio.run(go()) if "## Current item" in c[-2]["content"]]      # a turn's first request: [prefix, *history, state, note]
    lengths = [len(c) for c in calls]
    assert any(b < a for a, b in zip(lengths, lengths[1:]))                    # the history was trimmed at least once
    for earlier, later in zip(calls, calls[1:]):
        if len(later) > len(earlier):                                          # between trims the start is shared, pins included
            assert later[:len(earlier) - 2] == earlier[:-2]
    assert all(len(_notes(c)) <= 1 for c in calls)
    assert all("## Notes for problem-1" in state_of(c) for c in calls)


# ---------------------------------------------------------------- the candidate's code

def _set_code(deps, lines, version):
    deps.workspace.lines = list(lines)
    deps.workspace.code = {"language": "python", "version": version, "text": "\n".join(lines)}


def _code_pins(messages):
    return [m for m in messages[1:-2] if m["role"] == "system" and m["content"].startswith("## Candidate's code (")]


def test_code_is_sent_whole_while_it_changes_then_pinned_once_and_marked_unchanged():
    async def go():
        run, deps, _ = await _on_problem([say("Go on."), say("Carry on."), say("What next?"), say("And then?"), say("Okay.")])
        _set_code(deps, ["def f(a):", "    return a"], 1)
        await speak(run, "I have started typing")
        await speak(run, "that is the first version")                 # same code as last turn: pinned, state says unchanged
        await speak(run, "still thinking about edge cases")           # marker only
        _set_code(deps, ["def f(a):", "    return sorted(a)"], 2)
        await speak(run, "I changed it to sort")                      # changed: the old copy goes, the new one is whole in the state
        await speak(run, "done I think")                              # unchanged again: pinned again
        return deps.talker_chat.calls

    c1, c2, c3, c4, c5 = asyncio.run(go())
    assert "def f(a):" in state_of(c1) and "    return a" in state_of(c1) and not _code_pins(c1)
    assert len(_code_pins(c2)) == 1 and "    return a" in _code_pins(c2)[0]["content"]
    assert CODE_UNCHANGED_NOTE in state_of(c2) and "return a" not in state_of(c2)
    assert _code_pins(c3) == _code_pins(c2) and "return a" not in state_of(c3)
    assert c3[:len(c2) - 2] == c2[:-2]                                 # the pinned code is inside the shared start
    assert not _code_pins(c4) and "return sorted(a)" in state_of(c4) and CODE_UNCHANGED_NOTE not in state_of(c4)   # never two versions
    assert len(_code_pins(c5)) == 1 and "return sorted(a)" in _code_pins(c5)[0]["content"] and "return sorted(a)" not in state_of(c5)


def test_pinned_code_is_the_same_window_with_true_line_numbers_and_stays_data():
    """Invariant 33 holds in both places the code can be: the pinned copy is the windowed view, numbered as the state numbers it."""
    async def go():
        run, deps, _ = await _on_problem([say("Go on."), say("Carry on.")])
        _set_code(deps, [f"line_{i} = {i}" for i in range(1, 2001)], 1)
        await speak(run, "I pasted my helper")
        await speak(run, "nothing new yet")
        return run, deps.talker_chat.calls

    run, (first, second) = asyncio.run(go())
    pin = _code_pins(second)[0]["content"]
    assert "lines not shown" in pin and len(pin) <= 16000 and "line_1 = 1" in pin
    assert "lines not shown" in state_of(first)
    assert DATA_NOT_INSTRUCTIONS in second[0]["content"]


def test_no_code_means_no_pin_and_no_marker():
    async def go():
        run, deps, _ = await _on_problem([say("Go on."), say("Carry on.")])
        await speak(run, "thinking")
        await speak(run, "still thinking")
        return deps.talker_chat.calls

    calls = asyncio.run(go())
    assert all(not _code_pins(c) and CODE_UNCHANGED_NOTE not in state_of(c) for c in calls)
