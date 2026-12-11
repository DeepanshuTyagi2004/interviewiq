"""Answer keys (spec §6 stage 3): sandbox-verified DSA keys, swaps, caching, non-DSA extras."""
import asyncio

import pytest

from app.blueprint import answer_keys as K
from app.blueprint import selection as S
from app.blueprint import store
from app.blueprint.context import build_context
from app.blueprint.trace import StageError
from app.llm.client import LLMError
from tests.blueprint.fixtures import FakeLLM, MemoryTrace, behavioural_doc, dsa_doc, dsa_key_reply, request


class _Settings:
    blueprint_concurrency = 2
    blueprint_parallel = 2
    blueprint_quota_retries = 0
    blueprint_transient_retries = 0


@pytest.fixture()
def bank(monkeypatch):
    docs: dict[str, dict] = {}
    saved: dict[str, dict] = {}

    async def bank_problem(rt, slug):
        return docs.get(slug)

    async def get_key(key_id):
        return saved.get(key_id)

    async def save_key(doc):
        saved[doc["key_id"]] = doc

    monkeypatch.setattr(store, "bank_problem", bank_problem)
    monkeypatch.setattr(store, "get_answer_key", get_key)
    async def save_pending(doc):
        saved[doc["key_id"]] = {**doc, "review_state": "pending", "review_attempts": 0}

    async def mark_reviewed(key_id, key):
        saved[key_id].update(key=key, review_state="reviewed")

    async def bump(key_id, error):
        saved[key_id]["review_attempts"] += 1
        return saved[key_id]["review_attempts"]

    monkeypatch.setattr(store, "save_answer_key", save_key)
    monkeypatch.setattr(store, "save_pending_answer_key", save_pending)
    monkeypatch.setattr(store, "mark_key_reviewed", mark_reviewed)
    monkeypatch.setattr(store, "bump_review_attempt", bump)
    # build_answer_keys passes no review client: the shared one is a fake that answers like the generator.
    monkeypatch.setattr(K, "shared_review_llm", lambda settings: FakeLLM({"answer_key": dsa_key_reply()}))
    return docs, saved


def _plans(docs):
    ctx = build_context(request())
    pool = list(docs.values())
    return ctx, S.select(ctx, pool, S.DEFAULT_WEIGHTS, "seed")[0]


def test_dsa_key_is_verified_against_examples_and_cached(bank):
    docs, saved = bank
    p = dsa_doc("sum-it")
    key, hit = asyncio.run(K.key_for(FakeLLM({"answer_key": dsa_key_reply()}), MemoryTrace(), p, _Settings(), bypass_cache=False,
                                   review_llm=FakeLLM({"answer_key:sum-it:review": {"errors": []}})))
    assert not hit and key["reference_solution"]["verified_against_examples"] is True
    assert len(saved) == 1
    again, hit2 = asyncio.run(K.key_for(FakeLLM({}), MemoryTrace(), p, _Settings(), bypass_cache=False, review_llm=FakeLLM({})))
    assert hit2 and again == key


def test_a_wrong_solution_gets_one_repair_then_fails_and_is_not_cached(bank):
    docs, saved = bank
    wrong = dsa_key_reply("def solve(nums):\n    return 0\n")
    llm = FakeLLM({"answer_key": [wrong, wrong]})
    with pytest.raises(K.KeyFailed):
        asyncio.run(K.key_for(llm, MemoryTrace(), dsa_doc("sum-it"), _Settings(), bypass_cache=False, review_llm=llm))
    assert [c[0] for c in llm.calls] == ["answer_key:sum-it", "answer_key:sum-it:repair"]
    assert "expected 3, got 0" in llm.calls[1][1] and saved == {}


def test_failed_key_swaps_the_slot_to_its_next_candidate(bank, monkeypatch):
    docs, _ = bank
    for d in [dsa_doc(f"p{i}", tags=(t,)) for i, t in enumerate(["Array", "Graph", "Dynamic Programming", "Greedy", "Math", "Heap"])]:
        docs[d["slug"]] = d
    docs["hard"] = dsa_doc("hard", tags=("Trie",), difficulty="hard")
    ctx, plans = _plans(docs)
    bad = plans[0].pick.slug
    good = dsa_key_reply()
    wrong = dsa_key_reply("def solve(nums):\n    return -1\n")

    class Picky(FakeLLM):
        async def complete_full(self, system, user, *, label=""):
            return await super().complete_full(system, user, label="bad" if label.startswith(f"answer_key:{bad}") else "good")

    keyed = asyncio.run(K.build_answer_keys(ctx, plans, Picky({"bad": wrong, "good": good}), MemoryTrace(), _Settings()))
    assert keyed["core-1"]["problem"]["slug"] != bad
    assert plans[0].swaps and plans[0].swaps[0]["slug"] == bad
    assert any(r["slug"] == bad and r["outcome"] == "swapped_out" for r in plans[0].considered)


def test_key_generation_llm_unavailable_swaps_the_problem_instead_of_failing_the_run(bank):
    docs, _ = bank
    for d in [dsa_doc(f"p{i}", tags=(t,)) for i, t in enumerate(["Array", "Graph", "Dynamic Programming", "Greedy", "Math", "Heap"])]:
        docs[d["slug"]] = d
    docs["hard"] = dsa_doc("hard", tags=("Trie",), difficulty="hard")
    ctx, plans = _plans(docs)
    first = plans[0].pick.slug
    good = dsa_key_reply()

    class Down(FakeLLM):
        async def complete_full(self, system, user, *, label=""):
            if label.startswith(f"answer_key:{first}"):
                raise LLMError("LLM failed (model). Last error: deadline")
            return await super().complete_full(system, user, label="good")

    keyed = asyncio.run(K.build_answer_keys(ctx, plans, Down({"good": good}), MemoryTrace(), _Settings()))
    assert keyed["core-1"]["problem"]["slug"] != first
    assert plans[0].swaps and plans[0].swaps[0]["slug"] == first
    assert "answer_key:" in plans[0].swaps[0]["reason"]


def test_no_passing_candidate_fails_the_run(bank):
    docs, _ = bank
    for d in [dsa_doc(f"p{i}", tags=(t,)) for i, t in enumerate(["Array", "Graph", "Greedy"])] + [dsa_doc("h", tags=("Heap",), difficulty="hard")]:
        docs[d["slug"]] = d
    ctx, plans = _plans(docs)
    wrong = dsa_key_reply("def solve(nums):\n    return -1\n")
    with pytest.raises(StageError) as err:
        asyncio.run(K.build_answer_keys(ctx, plans, FakeLLM({"answer_key": wrong}), MemoryTrace(), _Settings()))
    assert err.value.code == "answer_key_failed"


def test_behavioural_key_keeps_the_bank_base_and_adds_extras(bank):
    p = behavioural_doc("conflict-1", "conflict-teamwork")
    extras = {"must_cover": ["their own action"], "key_insights": ["specific", "measurable"],
              "common_wrong_paths": [{"path": "blames others", "why_wrong": "no ownership", "nudge": "What did you do?"},
                                     {"path": "only 'we'", "why_wrong": "hides their role", "nudge": "What was your part?"}],
              "edge_cases": ["no work experience: accept a college project", "a team story with no personal role"]}
    key, _ = asyncio.run(K.key_for(FakeLLM({"answer_key": extras}), MemoryTrace(), p, _Settings(), bypass_cache=False))
    assert key["base"]["strong_answer_summary"] and key["key_insights"] == ["specific", "measurable"]


def test_behavioural_keys_are_cached_per_level_band_and_drop_another_companys_principle(bank):
    _, saved = bank
    p = behavioural_doc("conflict-2", "conflict-teamwork")
    p["content"]["principle"] = "Learn and Be Curious"
    extras = {"must_cover": ["their own action"], "key_insights": ["specific", "measurable"],
              "common_wrong_paths": [{"path": "blames others", "why_wrong": "no ownership", "nudge": "What did you do?"},
                                     {"path": "only 'we'", "why_wrong": "hides their role", "nudge": "What was your part?"}],
              "edge_cases": ["no work experience", "a team story with no personal role"]}
    llm = FakeLLM({"answer_key": extras})
    early, hit1 = asyncio.run(K.key_for(llm, MemoryTrace(), p, _Settings(), bypass_cache=False, band="early"))
    senior, hit2 = asyncio.run(K.key_for(llm, MemoryTrace(), p, _Settings(), bypass_cache=False, band="senior"))
    again, hit3 = asyncio.run(K.key_for(llm, MemoryTrace(), p, _Settings(), bypass_cache=False, band="early"))
    assert (hit1, hit2, hit3) == (False, False, True) and len(saved) == 2
    assert "principle" not in early["base"]
    assert "an intern, new graduate or SDE-1" in llm.calls[0][1] and "staff, principal or distinguished" in llm.calls[1][1]


def test_dsa_keys_get_a_reviewer_pass_and_only_reviewed_keys_are_final(bank):
    _, saved = bank
    p = dsa_doc("sum-reviewed")
    bad = dsa_key_reply()
    bad["approaches"][1]["time_complexity"] = "O(n^2)"
    review = {"errors": [{"field": "approaches", "claim": "O(n^2)", "correction": "one pass is O(n)"}],
              "approaches": [{"name": "Brute force", "idea": "try every pair of values", "time_complexity": "O(n^2)", "space_complexity": "O(1)"},
                             {"name": "Sum", "idea": "add all the values together", "time_complexity": "O(n)", "space_complexity": "O(1)"}]}
    gen = FakeLLM({"answer_key:sum-reviewed:review": review, "answer_key": bad})
    key, _ = asyncio.run(K.key_for(gen, MemoryTrace(), p, _Settings(), bypass_cache=False, review_llm=gen))
    assert key["reviewed"] and key["approaches"][1]["time_complexity"] == "O(n)" and len(saved) == 1
    # A review that can't run leaves the key unreviewed and stored as pending.
    p2 = dsa_doc("sum-unreviewed")
    failing = FakeLLM({"answer_key:sum-unreviewed:review": LLMError("LLM failed (model). Last error: HTTP 400"), "answer_key": dsa_key_reply()})
    key2, hit = asyncio.run(K.key_for(failing, MemoryTrace(), p2, _Settings(), bypass_cache=False, review_llm=failing))
    assert not key2.get("reviewed") and not hit and len(saved) == 2


# ---- fail-fast review and pending keys -------------------------------------------------------------

_REVIEW_OK = {"errors": []}
_BAD_REPLY = LLMError("LLM failed (model). Last error: malformed body")


def _pending_doc(p, key_state):
    """A stored verified-but-unreviewed DSA key, as key_for saves it."""
    key = dsa_key_reply()
    key["reference_solution"]["verified_against_examples"] = True
    key_id = store.answer_key_id(p["round_type"], p["slug"], p.get("content_hash"), K.P.key_version(p["round_type"], "early"))
    doc = {"key_id": key_id, "round_type": p["round_type"], "slug": p["slug"], "content_hash": p.get("content_hash"),
           "key": key, "created_at": "2026-12-11T00:00:00"}
    if key_state is not None:
        doc["review_state"] = key_state
    return key_id, doc


class _NoGen(FakeLLM):
    """A generator that fails the test if it is ever called."""

    async def complete_full(self, system, user, *, label=""):
        raise AssertionError(f"generation must not run: {label}")


def test_review_failure_keeps_unreviewed_key_and_saves_pending(bank):
    _, saved = bank
    gen = FakeLLM({"answer_key": dsa_key_reply()})
    rev = FakeLLM({"answer_key": _BAD_REPLY})
    key, hit = asyncio.run(K.key_for(gen, MemoryTrace(), dsa_doc("pend-1"), _Settings(), bypass_cache=False, review_llm=rev))
    assert not key.get("reviewed") and key["reference_solution"]["verified_against_examples"] is True and hit is False
    assert len(saved) == 1 and next(iter(saved.values()))["review_state"] == "pending"


def test_review_called_once_without_retry_or_repair(bank):
    gen = FakeLLM({"answer_key": dsa_key_reply()})
    rev = FakeLLM({"answer_key": _BAD_REPLY})
    asyncio.run(K.key_for(gen, MemoryTrace(), dsa_doc("pend-2"), _Settings(), bypass_cache=False, review_llm=rev))
    assert [c[0] for c in rev.calls] == ["answer_key:pend-2:review"]
    assert [c[0] for c in gen.calls] == ["answer_key:pend-2"]


def test_pending_cache_hit_reviews_without_regenerating(bank):
    _, saved = bank
    p = dsa_doc("pend-3")
    key_id, doc = _pending_doc(p, "pending")
    saved[key_id] = {**doc, "review_attempts": 0}
    rev = FakeLLM({"answer_key": _REVIEW_OK})
    key, hit = asyncio.run(K.key_for(_NoGen({}), MemoryTrace(), p, _Settings(), bypass_cache=False, review_llm=rev))
    assert key["reviewed"] is True and hit is True
    assert saved[key_id]["review_state"] == "reviewed" and saved[key_id]["key"]["reviewed"] is True
    assert [c[0] for c in rev.calls] == ["answer_key:pend-3:review"]


def test_pending_cache_hit_review_fails_returns_unreviewed(bank):
    _, saved = bank
    p = dsa_doc("pend-4")
    key_id, doc = _pending_doc(p, "pending")
    saved[key_id] = {**doc, "review_attempts": 0}
    key, hit = asyncio.run(K.key_for(_NoGen({}), MemoryTrace(), p, _Settings(), bypass_cache=False,
                                     review_llm=FakeLLM({"answer_key": _BAD_REPLY})))
    assert not key.get("reviewed") and hit is True
    assert saved[key_id]["review_attempts"] == 1 and saved[key_id]["review_state"] == "pending"


@pytest.mark.parametrize("state", ["reviewed", None])
def test_reviewed_and_legacy_docs_served_without_review(bank, state):
    _, saved = bank
    p = dsa_doc("pend-5")
    key_id, doc = _pending_doc(p, state)
    doc["key"]["reviewed"] = True
    saved[key_id] = doc
    rev = FakeLLM({})
    key, hit = asyncio.run(K.key_for(_NoGen({}), MemoryTrace(), p, _Settings(), bypass_cache=False, review_llm=rev))
    assert hit is True and key["reviewed"] is True and rev.calls == []


def test_review_failed_state_served_unreviewed_without_review(bank):
    _, saved = bank
    p = dsa_doc("pend-6")
    key_id, doc = _pending_doc(p, "review_failed")
    saved[key_id] = doc
    rev = FakeLLM({})
    key, hit = asyncio.run(K.key_for(_NoGen({}), MemoryTrace(), p, _Settings(), bypass_cache=False, review_llm=rev))
    assert hit is True and not key.get("reviewed") and rev.calls == []


def test_structured_without_repair_makes_one_call_when_the_reply_fails_validation():
    from app.blueprint.llm import structured
    from app.blueprint.models import DsaKeyReview
    llm = FakeLLM({"lbl": {"errors": "not a list"}})
    with pytest.raises(StageError):
        asyncio.run(structured(llm, MemoryTrace(), "answer_keys", "lbl", "sys", "user", DsaKeyReview, _Settings(), repair=False))
    assert len(llm.calls) == 1


def test_review_quota_error_is_not_waited_out_and_key_goes_on_unreviewed(bank):
    _, saved = bank
    gen = FakeLLM({"answer_key": dsa_key_reply()})
    rev = FakeLLM({"answer_key": LLMError("HTTP 429 rate limit")})

    class Q(_Settings):
        blueprint_quota_retries = 2

    key, hit = asyncio.run(K.key_for(gen, MemoryTrace(), dsa_doc("pend-q"), Q(), bypass_cache=False, review_llm=rev))
    assert [c[0] for c in rev.calls] == ["answer_key:pend-q:review"]
    assert not key.get("reviewed") and hit is False


def test_failed_review_never_downgrades_a_doc_another_run_reviewed(bank, monkeypatch):
    docs, saved = bank
    p = dsa_doc("pend-race")
    key_id, doc = _pending_doc(p, "reviewed")
    doc["key"]["reviewed"] = True
    stored = {}

    # The real store helper is insert-only; model it on the in-memory dict (the doc appears mid-run).
    async def pending_insert_only(d):
        saved.setdefault(d["key_id"], {**d, "review_state": "pending", "review_attempts": 0})

    monkeypatch.setattr(store, "save_pending_answer_key", pending_insert_only)

    class Racing(FakeLLM):
        async def complete_full(self, system, user, *, label=""):
            saved[key_id] = doc          # another run stores a reviewed key while this review runs
            return await super().complete_full(system, user, label=label)

    rev = Racing({"answer_key": _BAD_REPLY})
    key, hit = asyncio.run(K.key_for(FakeLLM({"answer_key": dsa_key_reply()}), MemoryTrace(), p, _Settings(),
                                     bypass_cache=True, review_llm=rev))
    assert not key.get("reviewed") and saved[key_id]["review_state"] == "reviewed"


# ---- background sweep ---------------------------------------------------------------------------------

def _sweep_setup(bank, monkeypatch, n, *, attempts=0):
    docs, saved = bank
    order = []
    for i in range(n):
        p = dsa_doc(f"sw-{i}")
        docs[p["slug"]] = p
        key_id, doc = _pending_doc(p, "pending")
        saved[key_id] = {**doc, "created_at": f"2026-12-11T00:{i:02d}:00", "review_attempts": attempts}
        order.append(key_id)

    async def pending(limit):
        rows = [d for d in saved.values() if d.get("review_state") == "pending"]
        return sorted(rows, key=lambda d: d["created_at"])[:limit]

    monkeypatch.setattr(store, "pending_answer_keys", pending)
    return saved, order


def test_sweep_reviews_pending_oldest_first_up_to_limit(bank, monkeypatch):
    saved, order = _sweep_setup(bank, monkeypatch, 12)
    rev = FakeLLM({"answer_key": _REVIEW_OK})
    counts = asyncio.run(K.review_pending_keys(_Settings(), limit=10, review_llm=rev))
    assert counts == {"reviewed": 10, "failed": 0, "gave_up": 0}
    assert [c[0] for c in rev.calls] == [f"answer_key:sw-{i}:review" for i in range(10)]
    assert [saved[k]["review_state"] for k in order[:10]] == ["reviewed"] * 10
    assert [saved[k]["review_state"] for k in order[10:]] == ["pending"] * 2


def test_sweep_attempts_each_key_once_and_survives_a_store_error_on_a_missing_problem(bank, monkeypatch):
    saved, order = _sweep_setup(bank, monkeypatch, 2)
    docs, _ = bank
    docs.pop("sw-0")     # the first key's bank problem is gone

    async def boom(key_id, error):
        raise RuntimeError("mongo down")

    monkeypatch.setattr(store, "bump_review_attempt", boom)
    counts = asyncio.run(K.review_pending_keys(_Settings(), limit=10, review_llm=FakeLLM({"answer_key": _REVIEW_OK})))
    assert counts == {"reviewed": 1, "failed": 1, "gave_up": 0}


def test_sweep_gives_up_after_three_failures(bank, monkeypatch):
    saved, order = _sweep_setup(bank, monkeypatch, 1, attempts=2)

    async def bump(key_id, error):
        saved[key_id]["review_attempts"] += 1
        if saved[key_id]["review_attempts"] >= 3:
            saved[key_id]["review_state"] = "review_failed"
        return saved[key_id]["review_attempts"]

    monkeypatch.setattr(store, "bump_review_attempt", bump)
    counts = asyncio.run(K.review_pending_keys(_Settings(), limit=10, review_llm=FakeLLM({"answer_key": _BAD_REPLY})))
    assert counts == {"reviewed": 0, "failed": 1, "gave_up": 1}
    assert saved[order[0]]["review_state"] == "review_failed"
