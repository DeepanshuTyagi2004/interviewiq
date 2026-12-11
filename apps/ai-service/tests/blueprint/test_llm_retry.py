"""Blueprint LLM calls: a transient failure (a malformed or truncated reply, a dropped connection) is
retried a few times; rate-limit waits are capped at two; a fatal status or a deadline overrun fails the
call at once. The error texts are the ones LLMClient and OpenRouterClient raise."""
import asyncio

import pytest

from app.blueprint import llm as L
from app.llm.client import LLMError

_MODEL = "openrouter/test"
CUT_OFF = f"LLM failed after 5 attempts ({_MODEL}). Last error: HTTP 200 but no salvageable JSON"
TRANSPORT = f"LLM failed after 5 attempts ({_MODEL}). Last error: transport error (ReadTimeout)"
RATE_LIMIT = f"LLM failed after 5 attempts ({_MODEL}). Last error: 429 rate limit"
OUT_OF_CREDIT = f"LLM failed ({_MODEL}). Last error: HTTP 402"
DEADLINE = "OpenRouter deadline exceeded after 600s"


class _Settings:
    blueprint_quota_retries = 1
    blueprint_transient_retries = 2


class _Flaky:
    def __init__(self, failures: list[str]):
        self.failures = failures
        self.calls = 0

    async def complete_full(self, system: str, user: str, *, label: str = ""):
        self.calls += 1
        if self.failures:
            raise LLMError(self.failures.pop(0))
        return {"ok": True}


@pytest.fixture
def sleeps(monkeypatch):
    waited: list[float] = []

    async def record(seconds):
        waited.append(seconds)
    monkeypatch.setattr(L.asyncio, "sleep", record)
    return waited


def test_cut_off_reply_is_retried_then_raised(sleeps):
    llm = _Flaky([CUT_OFF] * 3)
    with pytest.raises(LLMError):
        asyncio.run(L._complete(llm, "s", "u", "playbook:core-1", _Settings()))
    assert llm.calls == 3 and len(sleeps) == 2
    llm = _Flaky([CUT_OFF, CUT_OFF])
    assert asyncio.run(L._complete(llm, "s", "u", "playbook:core-1", _Settings())) == {"ok": True}
    assert llm.calls == 3


def test_transport_error_is_retried(sleeps):
    llm = _Flaky([TRANSPORT])
    assert asyncio.run(L._complete(llm, "s", "u", "persona", _Settings())) == {"ok": True}
    assert llm.calls == 2 and len(sleeps) == 1


def test_rate_limit_waits_at_most_twice(sleeps):
    class _Patient(_Settings):
        blueprint_quota_retries = 5
        blueprint_transient_retries = 0

    llm = _Flaky([RATE_LIMIT] * 5)
    with pytest.raises(LLMError):
        asyncio.run(L._complete(llm, "s", "u", "playbook:core-1", _Patient()))
    assert llm.calls == 3 and len(sleeps) == 2


def test_exhausted_balance_raises_at_once(sleeps):
    llm = _Flaky([OUT_OF_CREDIT])
    with pytest.raises(LLMError):
        asyncio.run(L._complete(llm, "s", "u", "persona", _Settings()))
    assert llm.calls == 1 and not sleeps


def test_deadline_is_not_retried(sleeps):
    llm = _Flaky([DEADLINE])
    with pytest.raises(LLMError):
        asyncio.run(L._complete(llm, "s", "u", "persona", _Settings()))
    assert llm.calls == 1 and not sleeps
