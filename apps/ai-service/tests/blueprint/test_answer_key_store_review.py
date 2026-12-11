"""store.py review helpers against a tiny fake collection (no database)."""
import asyncio
from types import SimpleNamespace

from app.blueprint import store


class _Coll:
    def __init__(self):
        self.calls = []
        self.doc = {"review_attempts": 3}

    async def find_one_and_update(self, flt, upd, **kw):
        self.calls.append(("find_one_and_update", flt, upd))
        return self.doc

    async def update_one(self, flt, upd, **kw):
        self.calls.append(("update_one", flt, upd))

    async def update_many(self, flt, upd, **kw):
        self.calls.append(("update_many", flt, upd))
        return SimpleNamespace(modified_count=4)


def _wire(monkeypatch):
    coll = _Coll()
    monkeypatch.setattr(store, "get_db", lambda: {store.ANSWER_KEYS: coll})
    return coll


def test_bump_only_touches_a_pending_doc(monkeypatch):
    coll = _wire(monkeypatch)
    assert asyncio.run(store.bump_review_attempt("k1", "boom")) == 3
    for _, flt, _upd in coll.calls:
        assert flt == {"key_id": "k1", "review_state": "pending"}     # a reviewed doc is never relabelled


def test_reset_failed_reviews_puts_them_back_to_pending(monkeypatch):
    coll = _wire(monkeypatch)
    assert asyncio.run(store.reset_failed_reviews()) == 4
    assert coll.calls == [("update_many", {"review_state": "review_failed"},
                           {"$set": {"review_state": "pending", "review_attempts": 0}})]
