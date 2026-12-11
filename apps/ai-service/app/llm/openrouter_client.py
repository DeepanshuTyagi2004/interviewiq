"""OpenRouter chat client for every non-live LLM call (decided 2026-12-02).

One OpenRouter key, a tier model (LLM_FAST_MODEL or LLM_SMART_MODEL) and OpenRouter's own model fallback
(LLM_FALLBACK_MODELS, sent as `models`), so a model outage or error is retried by OpenRouter on the next model
instead of by us. Same JSON salvage as LLMClient. 400/401/402/403/404 fail at once: a bad model id, an exhausted
balance or a bad key is not fixed by retrying.
"""
from __future__ import annotations

import asyncio

from app.config import Settings
from app.llm.client import LLMClient, LLMError, LLMResult

TIERS = ("fast", "smart")


class OpenRouterClient(LLMClient):
    _FATAL_STATUSES = frozenset({400, 401, 402, 403, 404})

    def __init__(self, settings: Settings, *, tier: str, max_output_tokens: int | None = None,
                 deadline_seconds: float | None = None, reasoning: dict | None = None,
                 retry_bad_reply: bool = True):
        if tier not in TIERS:
            raise ValueError(f"unknown LLM tier {tier!r}")
        key = settings.openrouter_api_key.strip()
        if not key:
            raise LLMError("OPENROUTER_API_KEY is not set.")
        model = settings.llm_smart_model if tier == "smart" else settings.llm_fast_model
        super().__init__(base_url=settings.openrouter_base_url, api_keys=[key], model=model,
                         timeout_seconds=settings.openrouter_timeout_seconds, provider="openrouter")
        self._tier = tier
        self._fallbacks = [m for m in settings.llm_fallback_models if m != model]
        self._max_tokens = max_output_tokens
        self._deadline_seconds = deadline_seconds
        self._reasoning = reasoning
        self._retry_bad_reply = retry_bad_reply

    async def complete_full(self, system: str, user: str, *, label: str = "llm") -> LLMResult:
        """The base call, with the whole call (retries included) bounded by deadline_seconds when set."""
        if self._deadline_seconds is None:
            return await super().complete_full(system, user, label=label)
        try:
            async with asyncio.timeout(self._deadline_seconds):
                return await super().complete_full(system, user, label=label)
        except TimeoutError:
            raise LLMError(f"OpenRouter deadline exceeded after {self._deadline_seconds:.0f}s") from None

    def _extra_payload(self) -> dict:
        extra: dict = {}
        if self._fallbacks:
            extra["models"] = [self._model, *self._fallbacks]
        if self._max_tokens:
            extra["max_tokens"] = self._max_tokens
        if self._reasoning is not None:
            extra["reasoning"] = self._reasoning
        return extra

    @property
    def routing_identity(self) -> dict:
        return {"provider": "openrouter", "tier": self._tier, "model": self._model,
                **({"fallback_models": self._fallbacks} if self._fallbacks else {})}
