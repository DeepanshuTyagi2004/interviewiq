"""The builders return OpenRouter clients only; the deadline and fatal-status rules hold."""
import asyncio

import httpx
import pytest

from app.config import Settings
from app.llm.client import (
    LLMError,
    build_llm_client,
    build_profile_scoring_llm_client,
    build_research_llm_client,
    build_resume_llm_client,
    build_task_llm_client,
)
from app.llm.openrouter_client import OpenRouterClient


def _settings(**extra) -> Settings:
    env = {"EXA_API_KEY": "x", "MONGODB_URL": "mongodb://localhost", "INTERNAL_API_KEY": "x", "OPENROUTER_API_KEY": "k"}
    env.update(extra)
    return Settings(_env_file=None, **env)


def test_every_builder_returns_an_openrouter_client_with_its_cap(monkeypatch):
    for name in ("RESEARCH_MAX_OUTPUT_TOKENS", "PROFILE_SCORING_MAX_OUTPUT_TOKENS", "RESUME_MAX_OUTPUT_TOKENS",
                 "LLM_FAST_MODEL", "LLM_SMART_MODEL", "LLM_FALLBACK_MODELS"):
        monkeypatch.delenv(name, raising=False)
    s = _settings()
    cases = [(build_research_llm_client(s), "fast", 2048),
             (build_profile_scoring_llm_client(s), "smart", 4096),
             (build_resume_llm_client(s), "fast", 8192)]
    for client, tier, cap in cases:
        assert isinstance(client, OpenRouterClient)
        assert client._tier == tier
        assert client._extra_payload()["max_tokens"] == cap


def test_backup_model_is_sent_as_models():
    s = _settings(LLM_FALLBACK_MODELS="anthropic/claude-haiku-5.5", LLM_FAST_MODEL="deepseek/deepseek-v4.1-flash-1017")
    client = build_research_llm_client(s)
    assert client._extra_payload()["models"] == ["deepseek/deepseek-v4.1-flash-1017", "anthropic/claude-haiku-5.5"]


def test_missing_key_raises_llm_error_from_every_builder():
    s = _settings(OPENROUTER_API_KEY="")
    builders = [lambda: build_task_llm_client(s, "fast"), lambda: build_llm_client(s),
                lambda: build_research_llm_client(s), lambda: build_profile_scoring_llm_client(s),
                lambda: build_resume_llm_client(s)]
    for build in builders:
        with pytest.raises(LLMError, match="OPENROUTER_API_KEY is not set."):
            build()


def test_deadline_ends_a_hung_call():
    async def go():
        client = build_task_llm_client(_settings(), "fast", deadline_seconds=0.05)

        async def handler(request):
            await asyncio.sleep(5)
            return httpx.Response(200, json={})

        await client._client.aclose()
        client._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        try:
            await client.complete_full("sys", "user", label="t")
        finally:
            await client.aclose()

    with pytest.raises(LLMError, match="deadline exceeded"):
        asyncio.run(go())


def test_fatal_status_raises_without_retry():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(402, json={"error": {"message": "no credit"}})

    async def go():
        client = build_task_llm_client(_settings(), "fast")
        await client._client.aclose()
        client._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        try:
            await client.complete_full("sys", "user", label="t")
        finally:
            await client.aclose()

    with pytest.raises(LLMError):
        asyncio.run(go())
    assert calls["n"] == 1
