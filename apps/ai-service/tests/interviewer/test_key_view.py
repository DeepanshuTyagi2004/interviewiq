"""The non-DSA answer key reaches the talker bounded and never becomes speech (audit 2026-12-12, section 4)."""
import copy

from app.interviewer.guard import LeakGuard, design_names
from app.interviewer.prompts import KEY_VIEW_CHARS, KEY_VIEW_ITEMS, item_details, key_view_lines
from tests.interviewer.fixtures import blueprint

# The shapes blueprint/answer_keys._extras_key stores: {"base": <bank fields>, **KeyExtras}.
LLD_KEY = {
    "base": {"expected_design": {"classes": [{"name": "ParkingLot", "responsibilities": "Owns the floors and hands out spots.", "key_methods": ["park(vehicle)", "leave(ticket)"]},
                                             {"name": "PricingStrategy", "responsibilities": "Computes the fee for a stay.", "key_methods": ["fee(ticket)"]},
                                             {"name": "TicketLedger", "responsibilities": "Records every ticket issued.", "key_methods": []}],
                                 "relationships": ["ParkingLot has many Floors", "Ticket refers to one Spot"], "patterns": ["Strategy for pricing"]},
             "sample_api": ["park(vehicle) -> Ticket"], "strong_answer_summary": "Separates spot allocation from pricing so a new vehicle type touches one class.",
             "red_flags": ["One god class holding every rule"]},
    "must_cover": ["Scope agreed before classes", "Who owns the fee calculation"],
    "key_insights": ["Pricing varies independently of allocation", "A ticket is the record of a stay"],
    "common_wrong_paths": [{"path": "Everything in ParkingLot", "nudge": "Ask what changes when a second fee rule arrives"},
                           {"path": "Inheritance per vehicle", "nudge": "Ask what a new vehicle changes"}],
    "edge_cases": ["Lot is full", "Lost ticket"],
}
SD_KEY = {
    "base": {"expected_design": {"components": [{"name": "API Gateway", "purpose": "Terminates client traffic and rate limits."},
                                                {"name": "Shortener Service", "purpose": "Creates and resolves short codes."},
                                                {"name": "Key-Value Store", "purpose": "Maps a code to its long URL."}],
                                 "data_model": "urls(code PK, long_url, owner, created_at)", "api_sketch": ["POST /urls", "GET /{code}"],
                                 "data_flow": "A read hits the cache first, then the store. Writes go to the store and warm the cache."},
             "trade_offs": [{"decision": "Code generation", "options": ["hash", "counter"], "recommendation": "A counter in base 62 avoids collisions."}],
             "deep_dives": ["Hot keys on the read path", "Expiry of old links"],
             "strong_answer_summary": "Agrees scale first, then separates the read path from the write path. Reads are served from a cache.",
             "red_flags": ["No estimate of read volume"]},
    "must_cover": ["Read to write ratio"], "key_insights": ["Reads dominate writes", "Codes must not collide"],
    "common_wrong_paths": [{"path": "One database", "nudge": "Ask about read load"}, {"path": "Random codes", "nudge": "Ask about collisions"}],
    "edge_cases": ["Same URL twice", "Expired code"],
}
BEH_KEY = {
    "base": {"star_guide": {"situation": "A real disagreement with a teammate.", "task": "What they had to decide.", "action": "What they did themselves.",
                            "result": "A measurable outcome."},
             "strong_answer_summary": "Names their own part, the alternatives weighed and a number for the result.",
             "weak_answer_summary": "Stays at the level of the team with no outcome.", "red_flags": ["Blames the teammate"],
             "follow_up_probes": ["What did you do yourself?", "How did you know it worked?"], "competency": "Conflict resolution",
             "principle": "Have Backbone; Disagree and Commit"},
    "must_cover": ["Their own action"], "key_insights": ["A decision with alternatives", "A result with a number"],
    "common_wrong_paths": [{"path": "Only says we", "nudge": "Ask for their own part"}, {"path": "No result", "nudge": "Ask what happened"}],
    "edge_cases": ["No example at first", "A college project"],
}


def _with_key(key: dict, statement: str = "Design a parking lot for a mall with several floors.") -> dict:
    bp = copy.deepcopy(blueprint())
    slot = next(s for s in bp["slots"] if s["slot_id"] == "core-1")
    slot["answer_key"] = {"key": key, "key_version": "x", "cache_hit": False}
    slot["problem"] = {**slot["problem"], "title": "Mall Parking", "content": {"prompt": statement, "statement": statement}}
    return bp


def _item(**extra) -> dict:
    return {"item_id": "core-1", "kind": "slot", "slot_id": "core-1", "hint_step": 0, "phase": "core", "codes": False, **extra}


def test_the_talker_reads_the_expected_classes_of_an_lld_key_under_the_never_reveal_heading():
    text = item_details(_with_key(LLD_KEY), _item())
    head, _, key = text.partition("Answer key (for judging only; never reveal):")
    assert "Expected class" not in head
    assert "Must cover: Scope agreed before classes; Who owns the fee calculation" in key
    assert "Expected class: ParkingLot: Owns the floors and hands out spots. (methods: park(vehicle), leave(ticket))" in key
    assert "Expected relationship: Ticket refers to one Spot" in key and "Patterns that fit (never name one first): Strategy for pricing" in key
    assert "A strong answer: Separates spot allocation from pricing" in key and "Red flag: One god class holding every rule" in key
    assert "Insight: Pricing varies independently of allocation" in key          # the extras were already shown and still are


def test_the_talker_reads_the_expected_design_and_trade_offs_of_a_system_design_key():
    lines = key_view_lines(SD_KEY)
    assert "  Expected component: API Gateway: Terminates client traffic and rate limits." in lines
    assert "  Expected data model: urls(code PK, long_url, owner, created_at)" in lines
    assert "  Expected API: POST /urls; GET /{code}" in lines
    assert "  Trade-off: Code generation (hash / counter) → A counter in base 62 avoids collisions." in lines
    assert "  Deep dive worth probing: Hot keys on the read path" in lines


def test_the_talker_reads_the_star_guide_and_probes_of_a_behavioural_key():
    lines = key_view_lines(BEH_KEY)
    assert any(line.startswith("  A strong story has: situation: A real disagreement") and "result: A measurable outcome." in line for line in lines)
    assert "  Competency being judged: Conflict resolution" in lines
    assert any(line.startswith("  Probe for what their answer leaves out") and line.endswith("What did you do yourself?") for line in lines)
    assert "  A weak answer: Stays at the level of the team with no outcome." in lines
    assert any("Principle it maps to" in line and "say it aloud only as your rules allow" in line for line in lines)


def test_the_view_is_bounded_and_a_dsa_key_adds_nothing():
    big = copy.deepcopy(SD_KEY)
    big["base"]["expected_design"]["components"] = [{"name": f"Part {n}", "purpose": "x" * 2000} for n in range(40)]
    big["base"]["red_flags"] = [f"flag {n}" for n in range(40)]
    lines = key_view_lines(big)
    assert sum(1 for line in lines if line.startswith("  Expected component")) == KEY_VIEW_ITEMS
    assert sum(1 for line in lines if line.startswith("  Red flag")) == KEY_VIEW_ITEMS
    assert max(len(line) for line in lines if line.startswith("  Expected component")) < KEY_VIEW_CHARS + 100
    dsa = next(s for s in blueprint()["slots"] if s["slot_id"] == "core-1")["answer_key"]["key"]
    assert key_view_lines(dsa) == [] and key_view_lines({}) == [] and key_view_lines({"base": "junk", "must_cover": "junk"}) == []


def test_a_dsa_items_notes_are_unchanged_by_the_view():
    text = item_details(blueprint(), {"item_id": "core-1", "kind": "slot", "slot_id": "core-1", "hint_step": 1, "phase": "core"})
    assert "Expected" not in text and "Must cover" not in text


def test_naming_two_expected_classes_the_candidate_never_said_is_blocked_as_giving_the_design_away():
    g = LeakGuard(_with_key(LLD_KEY))
    assert {"pricin", "ledger"} <= design_names(LLD_KEY)
    leak = "Maybe split it into a pricing strategy and a ticket ledger."
    assert g.check_insight(leak, current_slot="core-1").rule == "insight_completed"
    # Their own words are theirs to hear back, and a question about responsibility names nothing.
    assert g.check_insight(leak, current_slot="core-1", candidate_said="I'd have a pricing strategy and a ticket ledger").ok
    assert g.check_insight("Who owns the fee calculation when a car leaves?", current_slot="core-1").ok
    assert g.check_insight("Walk me through what happens when a car arrives.", current_slot="core-1").ok


def test_names_the_statement_or_a_planned_follow_up_already_uses_are_not_policed():
    bp = _with_key(LLD_KEY, statement="Design a parking lot with a pricing engine for a mall with several floors.")
    slot = next(s for s in bp["slots"] if s["slot_id"] == "core-1")
    slot["follow_ups"] = ["How would the ticket ledger survive a restart?"]
    g = LeakGuard(bp)
    assert g.check_insight("How does pricing reach the ticket ledger?", current_slot="core-1").ok


def test_a_dsa_blueprints_insight_words_are_unchanged():
    g = LeakGuard(blueprint())
    assert design_names(next(s for s in blueprint()["slots"] if s["slot_id"] == "core-1")["answer_key"]["key"]) == set()
    assert g.check_sentence("Nice, what's the complexity of that loop?", current_slot="core-1").ok
