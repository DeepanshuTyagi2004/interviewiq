"""scripts/prebuild_answer_keys.py: target planning, cache skipping and the build limit (no database, no LLM)."""
import asyncio
import importlib.util
import os
import sys

import pytest

from app.blueprint import prompts as P

SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                      "scripts", "prebuild_answer_keys.py")


@pytest.fixture()
def mod():
    spec = importlib.util.spec_from_file_location("prebuild_answer_keys_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    # A dataclass with string annotations looks its module up in sys.modules (Python 3.12+ raises without it).
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
        yield module
    finally:
        sys.modules.pop(spec.name, None)


def _doc(round_type, slug):
    return {"round_type": round_type, "slug": slug, "content_hash": f"h-{slug}", "content": {"x": 1}}


@pytest.fixture()
def bank(mod, monkeypatch):
    """Fake bank: pools by round type, a stored-key set, and a recording key_for."""
    state = {"pools": {}, "stored": set(), "built": []}

    async def load_pool(round_type, culture=False):
        return state["pools"].get(round_type, [])

    async def bank_problem(round_type, slug):
        for docs in state["pools"].values():
            for d in docs:
                if d["round_type"] == round_type and d["slug"] == slug:
                    return d
        return None

    async def get_key(key_id):
        return {"key_id": key_id} if key_id in state["stored"] else None

    async def key_for(llm, trace, problem, settings, *, bypass_cache, band="early", review_llm=None):
        await asyncio.sleep(0)
        state["built"].append((problem["slug"], band))
        trace.llm("answer_keys", {"tokens": {"prompt": 10, "completion": 5}})
        return {"reviewed": True}, False

    monkeypatch.setattr(mod.selection, "load_pool", load_pool)
    monkeypatch.setattr(mod.store, "bank_problem", bank_problem)
    monkeypatch.setattr(mod.store, "get_answer_key", get_key)
    monkeypatch.setattr(mod.answer_keys, "key_for", key_for)
    return state


def _key_id(mod, doc, band):
    return mod.store.answer_key_id(doc["round_type"], doc["slug"], doc["content_hash"], P.key_version(doc["round_type"], band))


def _run(mod, targets, **kw):
    return asyncio.run(mod.run(targets, settings=object(), llm=object(), **kw))


def test_skips_cached_keys(mod, bank):
    docs = [_doc("dsa", "a"), _doc("dsa", "b"), _doc("dsa", "c")]
    bank["pools"]["dsa"] = docs
    bank["stored"] = {_key_id(mod, docs[0], "early"), _key_id(mod, docs[1], "early")}   # reviewed or pending: both present
    targets = asyncio.run(mod.plan_targets(["dsa"], mod.BANDS))
    report = _run(mod, targets, all_=True)
    assert report.skipped_cached == 2
    assert report.built == 1
    assert bank["built"] == [("c", "early")]


def test_stops_at_limit_without_all(mod, bank):
    bank["pools"]["dsa"] = [_doc("dsa", f"p{i}") for i in range(30)]
    targets = asyncio.run(mod.plan_targets(["dsa"], mod.BANDS))
    report = _run(mod, targets, limit=20, all_=False, concurrency=4)
    assert report.built == 20
    assert len(bank["built"]) == 20


def test_all_ignores_limit(mod, bank):
    bank["pools"]["dsa"] = [_doc("dsa", f"p{i}") for i in range(30)]
    targets = asyncio.run(mod.plan_targets(["dsa"], mod.BANDS))
    report = _run(mod, targets, limit=20, all_=True, concurrency=4)
    assert report.built == 30
    assert report.prompt_tokens == 300 and report.completion_tokens == 150


def test_dsa_targets_one_band_non_dsa_every_band(mod, bank):
    bank["pools"]["dsa"] = [_doc("dsa", "d1"), _doc("online-assessment", "o1")]
    bank["pools"]["lld"] = [_doc("lld", "l1")]
    targets = asyncio.run(mod.plan_targets(["dsa", "lld"], mod.BANDS))
    by_slug = {}
    for ref, band in targets:
        by_slug.setdefault(ref["slug"], []).append(band)
    assert len(by_slug["d1"]) == 1 and len(by_slug["o1"]) == 1
    assert sorted(by_slug["l1"]) == sorted(set(P.LEVEL_BAND.values()))
    assert len(by_slug["l1"]) == len(set(P.LEVEL_BAND.values()))


def test_failure_is_reported_and_does_not_stop_the_batch(mod, bank, monkeypatch):
    bank["pools"]["dsa"] = [_doc("dsa", "bad"), _doc("dsa", "good")]

    async def key_for(llm, trace, problem, settings, *, bypass_cache, band="early", review_llm=None):
        if problem["slug"] == "bad":
            raise mod.answer_keys.KeyFailed("solution does not reproduce the examples")
        return {"reviewed": True}, False

    monkeypatch.setattr(mod.answer_keys, "key_for", key_for)
    targets = asyncio.run(mod.plan_targets(["dsa"], mod.BANDS))
    report = _run(mod, targets, all_=True)
    assert report.built == 1
    assert [slug for slug, _ in report.failed] == ["bad"]


def test_cost_is_summed_per_stored_key_and_failed_attempts_count(mod, bank, monkeypatch):
    bank["pools"]["dsa"] = [_doc("dsa", "ok1"), _doc("dsa", "ok2"), _doc("dsa", "bad")]

    async def key_for(llm, trace, problem, settings, *, bypass_cache, band="early", review_llm=None):
        trace.llm("answer_keys", {"tokens": {"prompt": 10, "completion": 5, "cost": 0.01}})
        if problem["slug"] == "bad":
            raise mod.answer_keys.KeyFailed("no")
        return {"reviewed": True}, False

    monkeypatch.setattr(mod.answer_keys, "key_for", key_for)
    targets = asyncio.run(mod.plan_targets(["dsa"], mod.BANDS))
    report = _run(mod, targets, all_=True)
    assert report.built == 2 and len(report.failed) == 1
    assert report.cost_usd == pytest.approx(0.03)          # the failed attempt's spend is included
    assert report.per_key_usd == pytest.approx(0.015)
    assert report.prompt_tokens == 30


def test_unreviewed_dsa_key_is_counted_pending_not_built(mod, bank, monkeypatch):
    bank["pools"]["dsa"] = [_doc("dsa", "p")]

    async def key_for(llm, trace, problem, settings, *, bypass_cache, band="early", review_llm=None):
        return {"reviewed": False}, False

    monkeypatch.setattr(mod.answer_keys, "key_for", key_for)
    report = _run(mod, asyncio.run(mod.plan_targets(["dsa"], mod.BANDS)), all_=True)
    assert report.pending == 1 and report.built == 0


def test_cache_check_runs_under_the_concurrency_limit(mod, bank, monkeypatch):
    bank["pools"]["dsa"] = [_doc("dsa", f"p{i}") for i in range(20)]
    active = {"now": 0, "max": 0}
    real = mod.store.get_answer_key

    async def get_key(key_id):
        active["now"] += 1
        active["max"] = max(active["max"], active["now"])
        await asyncio.sleep(0)
        active["now"] -= 1
        return await real(key_id)

    monkeypatch.setattr(mod.store, "get_answer_key", get_key)
    _run(mod, asyncio.run(mod.plan_targets(["dsa"], mod.BANDS)), all_=True, concurrency=3)
    assert active["max"] <= 3


def test_review_pending_makes_one_pass_without_resetting_by_default(mod, monkeypatch):
    calls = []

    async def sweep(settings, *, limit, review_llm=None):
        calls.append(limit)
        return {"reviewed": 2, "failed": 1, "gave_up": 0}

    async def reset():
        raise AssertionError("no reset without --retry-failed")

    monkeypatch.setattr(mod.answer_keys, "review_pending_keys", sweep)
    monkeypatch.setattr(mod.store, "reset_failed_reviews", reset)
    out = asyncio.run(mod.review_pending(object()))
    assert out == {"reviewed": 2, "failed": 1, "gave_up": 0}
    assert calls == [mod.PENDING_PASS_LIMIT]     # a single sweep call, never a loop of retries


def test_review_pending_retry_failed_resets_first_then_one_pass(mod, monkeypatch):
    order = []

    async def sweep(settings, *, limit, review_llm=None):
        order.append("sweep")
        return {"reviewed": 0, "failed": 0, "gave_up": 0}

    async def reset():
        order.append("reset")
        return 4

    monkeypatch.setattr(mod.answer_keys, "review_pending_keys", sweep)
    monkeypatch.setattr(mod.store, "reset_failed_reviews", reset)
    out = asyncio.run(mod.review_pending(object(), retry_failed=True))
    assert order == ["reset", "sweep"] and out["reset"] == 4
