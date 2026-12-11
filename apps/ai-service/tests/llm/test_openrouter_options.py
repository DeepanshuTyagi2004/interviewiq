"""OpenRouter client options: reasoning field, one-shot bad replies, bad-reply diagnostics."""
import asyncio
import json
import logging
from unittest.mock import AsyncMock

import httpx
import pytest

from app.blueprint.llm import blueprint_reasoning_param, build_blueprint_llm, build_review_llm
from app.config import Settings
from app.llm.client import LLMError, build_task_llm_client

KEY = "sk-secret-key-123456"
PROMPT = "UNIQUE-PROMPT-TEXT-XYZ"
CAPPED = {"choices": [{"message": {"content": None}, "finish_reason": "length", "native_finish_reason": "MAX_TOKENS"}],
          "usage": {"prompt_tokens": 321, "completion_tokens": 4096,
                    "completion_tokens_details": {"reasoning_tokens": 4000}}}


def _settings(**extra) -> Settings:
    env = {"EXA_API_KEY": "x", "MONGODB_URL": "mongodb://localhost", "INTERNAL_API_KEY": "x", "OPENROUTER_API_KEY": KEY}
    env.update(extra)
    return Settings(_env_file=None, **env)


def _run(client, handler, system="sys"):
    async def go():
        await client._client.aclose()
        client._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        try:
            return await client.complete_full(system, PROMPT, label="t")
        finally:
            await client.aclose()
    return asyncio.run(go())


def test_reasoning_field_sent_when_set():
    seen = []

    def handler(req):
        seen.append(json.loads(req.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"a": 1}'}}]})

    _run(build_task_llm_client(_settings(), "smart", reasoning={"effort": "low"}), handler)
    assert seen[0]["reasoning"] == {"effort": "low"}


def test_no_reasoning_field_by_default():
    seen = []

    def handler(req):
        seen.append(json.loads(req.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"a": 1}'}}]})

    _run(build_task_llm_client(_settings(), "smart"), handler)
    assert "reasoning" not in seen[0]


def test_blueprint_reasoning_param():
    assert blueprint_reasoning_param("") is None
    assert blueprint_reasoning_param("   ") is None
    assert blueprint_reasoning_param("none") == {"enabled": False}
    assert blueprint_reasoning_param("off") == {"enabled": False}
    assert blueprint_reasoning_param("low") == {"effort": "low"}


def test_builders_use_settings():
    s = _settings(BLUEPRINT_REASONING="low", BLUEPRINT_REVIEW_REASONING="low", BLUEPRINT_REVIEW_DEADLINE_SECONDS="42")
    bp, rv = build_blueprint_llm(s), build_review_llm(s)
    assert bp._extra_payload()["reasoning"] == {"effort": "low"} and bp._retry_bad_reply is True
    assert rv._extra_payload()["reasoning"] == {"effort": "low"} and rv._retry_bad_reply is False
    assert rv._deadline_seconds == 42 and rv._tier == "smart"
    assert rv._extra_payload()["max_tokens"] == s.blueprint_openrouter_max_output_tokens
    assert "reasoning" not in build_blueprint_llm(_settings())._extra_payload()


def test_bad_reply_fails_once_when_retry_disabled(monkeypatch):
    sleep = AsyncMock()
    monkeypatch.setattr(asyncio, "sleep", sleep)
    calls = {"n": 0}

    def handler(req):
        calls["n"] += 1
        return httpx.Response(200, json=CAPPED)

    with pytest.raises(LLMError) as ei:
        _run(build_task_llm_client(_settings(), "smart", retry_bad_reply=False), handler)
    assert calls["n"] == 1
    assert ei.value.reason == "output_cap"
    sleep.assert_not_awaited()


def test_bad_reply_still_retries_by_default(monkeypatch):
    monkeypatch.setattr(asyncio, "sleep", AsyncMock())
    calls = {"n": 0}

    def handler(req):
        calls["n"] += 1
        return httpx.Response(200, json=CAPPED)

    with pytest.raises(LLMError):
        _run(build_task_llm_client(_settings(), "smart"), handler)
    assert calls["n"] > 1


def test_unparseable_reply_reason_is_bad_reply():
    def handler(req):
        return httpx.Response(200, json={"choices": [{"message": {"content": "sorry, no"}, "finish_reason": "stop"}]})

    with pytest.raises(LLMError) as ei:
        _run(build_task_llm_client(_settings(), "smart", retry_bad_reply=False), handler)
    assert ei.value.reason == "bad_reply"


def test_bad_reply_logs_diagnostics(caplog):
    def handler(req):
        return httpx.Response(200, json=CAPPED)

    with caplog.at_level(logging.WARNING):
        with pytest.raises(LLMError):
            _run(build_task_llm_client(_settings(), "smart", retry_bad_reply=False), handler)
    text = "\n".join(r.getMessage() for r in caplog.records)
    assert "finish_reason=length" in text and "content=null" in text
    assert "prompt_tokens=321" in text and "completion_tokens=4096" in text and "reasoning_tokens=4000" in text
    assert KEY not in text and PROMPT not in text


def _unparseable_log(caplog, **kw):
    def handler(req):
        return httpx.Response(200, json={"choices": [{"message": {"content": "sorry, no HEADTEXT"}, "finish_reason": "stop"}]})

    with caplog.at_level(logging.WARNING):
        with pytest.raises(LLMError):
            _run(build_task_llm_client(_settings(), "smart", **kw), handler)
    return "\n".join(r.getMessage() for r in caplog.records)


def test_reply_head_logged_only_when_retry_disabled(caplog):
    text = _unparseable_log(caplog, retry_bad_reply=False)
    assert "head=" in text and "HEADTEXT" in text


def test_reply_head_not_logged_by_default(monkeypatch, caplog):
    monkeypatch.setattr(asyncio, "sleep", AsyncMock())
    text = _unparseable_log(caplog)
    assert "content_chars=" in text and "head=" not in text and "HEADTEXT" not in text


def test_empty_content_length_is_output_cap():
    calls = {"n": 0}

    def handler(req):
        calls["n"] += 1
        return httpx.Response(200, json={"choices": [{"message": {"content": ""}, "finish_reason": "length"}],
                                         "usage": {}})

    with pytest.raises(LLMError) as ei:
        _run(build_task_llm_client(_settings(), "smart", retry_bad_reply=False), handler)
    assert calls["n"] == 1
    assert ei.value.reason == "output_cap"


def test_review_llm_reasoning_off_by_default():
    s = _settings()
    assert build_review_llm(s)._extra_payload()["reasoning"] == {"enabled": False}
    assert "reasoning" not in build_blueprint_llm(s)._extra_payload()


def test_review_llm_reasoning_follows_its_own_setting():
    s = _settings(BLUEPRINT_REASONING="low", BLUEPRINT_REVIEW_REASONING="")
    assert "reasoning" not in build_review_llm(s)._extra_payload()
    assert build_blueprint_llm(s)._extra_payload()["reasoning"] == {"effort": "low"}
