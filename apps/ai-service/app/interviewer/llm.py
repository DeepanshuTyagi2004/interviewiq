"""OpenRouter for the live interviewer (spec §2, §3): streamed talker turns with tool calls, and JSON
director briefs. OpenAI-compatible, through the `openai` SDK; no retries here (the callers decide)."""
from __future__ import annotations

import asyncio
import copy
import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Literal

import httpx
from openai import AsyncOpenAI

logger = logging.getLogger(__name__)

# Spec §3: the lowest-latency provider that supports every parameter we send (tools), OpenRouter's
# own fallbacks allowed, and never a provider that retains or trains on prompts (personal data).
# max_price (USD per million tokens) is the standard DeepSeek flash tier: a rehearsal (2026-10-17) had the fastest endpoint of
# the moment at twice that price with almost no prompt caching, and the round cost three times as much.
PROVIDER_ROUTING: dict[str, Any] = {
    "sort": "latency", "require_parameters": True, "allow_fallbacks": True, "data_collection": "deny",
    "max_price": {"prompt": 0.3, "completion": 1.2},
}


def talker_routing(order: str) -> dict[str, Any]:
    """The talker's provider preferences. With a pinned `order` (comma-separated provider names) the listed providers are tried in
    that sequence and `sort` is dropped, since OpenRouter documents that setting either one turns load balancing off but not how they
    combine; fallbacks to other providers stay allowed so an outage of the pinned one does not break a round."""
    names = [n.strip() for n in (order or "").split(",") if n.strip()]
    if not names:
        return PROVIDER_ROUTING
    return {**{k: v for k, v in PROVIDER_ROUTING.items() if k != "sort"}, "order": names}


class LLMUnavailable(Exception):
    """The call failed, timed out or returned something unusable."""


class LLMBillingError(LLMUnavailable):
    """The key is refused or out of credit (HTTP 401/402/403, or OpenRouter's insufficient-credits body). The same key serves every model, so
    a fallback model cannot help and a retry only repeats the charge-free failure: callers stop at once and say so (audit 2026-12-10: every SDK
    error became a plain LLMUnavailable, so an empty balance looked like a provider blip and was retried for the whole round)."""


BILLING_STATUSES = frozenset({401, 402, 403})
# OpenRouter's wording when the balance is empty or the key's limit is hit; it comes as a 402 but some gateways pass it on in a 200/400 body.
BILLING_PHRASES = ("insufficient credits", "requires more credits", "insufficient_quota", "key limit exceeded", "credit limit")


def wrap_error(exc: BaseException) -> LLMUnavailable:
    """An SDK or transport error as ours: billing for 401/402/403 or an insufficient-credits body; 429, 5xx, timeouts stay plain LLMUnavailable."""
    status = getattr(exc, "status_code", None)
    text = str(exc)
    if status in BILLING_STATUSES or (status not in (429,) and any(p in text.lower() for p in BILLING_PHRASES)):
        return LLMBillingError(text)
    return LLMUnavailable(text)


def reasoning_param(setting: str) -> dict[str, Any]:
    s = (setting or "").strip().lower()
    return {"enabled": False} if s in ("", "none", "off") else {"effort": s}


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]
    # Set when the model's arguments were not a JSON object: the executor refuses the call with this text instead of running it with `{}`
    # (audit 2026-12-10: a cut-off argument string became `{}` and the tool ran).
    error: str | None = None


@dataclass
class StreamEvent:
    kind: Literal["text", "tool_call", "done"]
    text: str = ""
    tool_call: ToolCall | None = None
    usage: dict[str, Any] = field(default_factory=dict)
    provider: str | None = None


class OpenRouterChat:
    def __init__(self, *, api_key: str, base_url: str, model: str, reasoning: str, timeout_s: float,
                 http_client: httpx.AsyncClient | None = None, routing: dict[str, Any] | None = None,
                 session_id: str | None = None, temperature: float | None = None, sticky_provider: bool = False,
                 role: str = "", on_usage: Any = None) -> None:
        # Cost per round (cost.CostMeter.on_model_usage): called as on_usage(role, kind, usage) for every answered request ("call"), every warm-up
        # ("warm_up") and every stream closed before its end ("unfinished": the losing side of the talker's race, a reply cut off). Never awaited,
        # and a sink that raises is ignored: metering must not cost a reply.
        self.role = role
        self.on_usage = on_usage
        self._client = AsyncOpenAI(api_key=api_key, base_url=base_url, timeout=timeout_s, max_retries=0, http_client=http_client)
        self.model = model
        self.reasoning = reasoning
        self.routing = routing or PROVIDER_ROUTING      # a caller off the live path (the rehearsal judge) may drop the price cap
        # OpenRouter's sticky-routing key: later requests with it go to the provider that served the first one, so its prompt cache is hit.
        self.session_id = session_id
        self.temperature = temperature       # None leaves the provider's default (the warm-up and the rehearsal judge)
        # Provider stickiness: with `sticky_provider` the first upstream provider that answers is preferred for every later request of this chat
        # (`order: [it]`, fallbacks still allowed). `sort: latency` alone moved briefs between providers and the prompt cache hit only 53 % of
        # the time (03bc5a6f). A dict, so the copies made by `with_temperature` learn and use the same choice.
        self.sticky_provider = sticky_provider
        self._learned: dict[str, str] = {}

    def with_temperature(self, temperature: float | None) -> "OpenRouterChat":
        """The same chat (client, model, routing, sticky key) at another temperature: a classifier that shares the talker's model must not sample at
        the talker's temperature."""
        other = copy.copy(self)
        other.temperature = temperature
        return other

    def with_role(self, role: str) -> "OpenRouterChat":
        """The same chat under another role name for the cost meter (the small checks share the talker's model and key)."""
        other = copy.copy(self)
        other.role = role
        return other

    def _meter(self, kind: str, usage: dict[str, Any] | None) -> None:
        if self.on_usage is None:
            return
        try:
            self.on_usage(self.role, kind, usage or {})
        except Exception:  # noqa: BLE001 - a cost record must never break a request
            logger.debug("usage sink failed", exc_info=True)

    def _sampling(self) -> dict[str, Any]:
        return {} if self.temperature is None else {"temperature": self.temperature}

    @property
    def learned_provider(self) -> str | None:
        return self._learned.get("provider")

    def _learn(self, provider: str | None) -> None:
        if self.sticky_provider and provider and "provider" not in self._learned:
            self._learned["provider"] = provider

    def _routing_now(self) -> dict[str, Any]:
        """The routing for this request: a pinned `order` (talker_routing / INTERVIEWER_*_PROVIDER_ORDER) wins; otherwise the learned provider."""
        learned = self.learned_provider
        if not learned or "order" in self.routing:
            return self.routing
        return {**{k: v for k, v in self.routing.items() if k != "sort"}, "order": [learned], "allow_fallbacks": True}

    def _extra(self) -> dict[str, Any]:
        extra: dict[str, Any] = {"provider": self._routing_now(), "reasoning": reasoning_param(self.reasoning), "usage": {"include": True}}
        if self.session_id:
            extra["session_id"] = self.session_id
        return extra

    async def warm_up(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None,
                      schema_name: str | None = None, schema: dict[str, Any] | None = None) -> bool:
        """One max_tokens=1 request with the round's real system prefix and tool list, so the first spoken turn finds the connection open
        and the prompt prefix already in the provider's cache (the greeting measured 4.4 s cold). Never raises: False if it failed."""
        kwargs: dict[str, Any] = {"tools": tools} if tools else {}
        if schema is not None:      # the director's request carries a response_format: warm the same request shape
            kwargs["response_format"] = {"type": "json_schema", "json_schema": {"name": schema_name or "brief", "schema": schema, "strict": False}}
        try:
            response = await self._client.chat.completions.create(model=self.model, messages=messages, max_tokens=1, extra_body=self._extra(), **kwargs)
            self._learn((getattr(response, "model_extra", None) or {}).get("provider"))
            usage = getattr(response, "usage", None)
            self._meter("warm_up", usage.model_dump() if hasattr(usage, "model_dump") else None)      # a warm-up bills its whole prompt
            return True
        except Exception:  # noqa: BLE001 - a warm-up is only an optimisation
            return False

    async def stream(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None,
                     max_tokens: int = 400) -> AsyncIterator[StreamEvent]:
        kwargs: dict[str, Any] = {"tools": tools} if tools else {}
        # A stream that is closed or cancelled before its last event returns no usage, but its prompt was sent (and may be billed): the loser of the
        # talker's race, a reply the candidate cut. `outcome` says which end this request had, for the cost meter.
        outcome = "unfinished"
        response: Any = None
        try:
            try:
                response = await self._client.chat.completions.create(
                    model=self.model, messages=messages, stream=True, max_tokens=max_tokens, extra_body=self._extra(), **self._sampling(), **kwargs)
            except Exception as exc:  # noqa: BLE001 - any SDK or transport failure means "unavailable" (billing when the key is refused)
                outcome = "failed"
                raise wrap_error(exc) from exc
            pending: dict[int, dict[str, str]] = {}
            usage: dict[str, Any] = {}
            provider: str | None = None
            try:
                async for chunk in response:
                    provider = provider or (chunk.model_extra or {}).get("provider")
                    if chunk.usage is not None:
                        usage = chunk.usage.model_dump()
                    if not chunk.choices:
                        continue
                    delta = chunk.choices[0].delta
                    if delta.content:
                        yield StreamEvent("text", text=delta.content)
                    for tc in delta.tool_calls or []:
                        slot = pending.setdefault(tc.index, {"id": "", "name": "", "arguments": ""})
                        if tc.id:
                            slot["id"] = tc.id
                        if tc.function is not None:
                            slot["name"] += tc.function.name or ""
                            slot["arguments"] += tc.function.arguments or ""
            except LLMUnavailable:
                outcome = "failed"
                raise
            except Exception as exc:  # noqa: BLE001
                outcome = "failed"
                raise wrap_error(exc) from exc
            self._learn(provider)
            outcome = "done"               # the provider answered in full: what follows is ours, and the usage is known
            self._meter("call", usage)
            for index in sorted(pending):
                slot = pending[index]
                error: str | None = None
                try:
                    args = json.loads(slot["arguments"] or "{}")
                except json.JSONDecodeError:
                    args, error = {}, f"the arguments are not valid JSON: {slot['arguments'][:120]!r}"
                if error is None and not isinstance(args, dict):
                    args, error = {}, f"the arguments are not a JSON object: {slot['arguments'][:120]!r}"
                yield StreamEvent("tool_call", tool_call=ToolCall(slot["id"] or f"call_{index}", slot["name"], args, error=error))
            yield StreamEvent("done", usage=usage, provider=provider)
        finally:
            if outcome == "unfinished":
                self._meter("unfinished", {"prompt_chars": _chars(messages)})
                # Close the HTTP stream so the provider stops generating for a reply nobody will read (the SDK's stream has `close`; fakes may not).
                close = getattr(response, "close", None)
                if callable(close):
                    try:
                        await asyncio.shield(close())
                    except BaseException:  # noqa: BLE001 - already leaving; nothing to do about a close that fails
                        pass

    async def json(self, messages: list[dict[str, Any]], schema_name: str, schema: dict[str, Any],
                   max_tokens: int = 3000) -> tuple[dict[str, Any], dict[str, Any]]:
        try:
            response = await self._client.chat.completions.create(
                model=self.model, messages=messages, max_tokens=max_tokens, extra_body=self._extra(), **self._sampling(),
                response_format={"type": "json_schema", "json_schema": {"name": schema_name, "schema": schema, "strict": False}})
        except Exception as exc:  # noqa: BLE001
            raise wrap_error(exc) from exc
        provider = (getattr(response, "model_extra", None) or {}).get("provider")
        self._learn(provider)
        usage = response.usage.model_dump() if response.usage else {}
        self._meter("call", usage)                       # billed whether or not the reply parses
        content = (response.choices[0].message.content or "").strip() if response.choices else ""
        try:
            data = json.loads(content)
        except json.JSONDecodeError as exc:
            if response.choices and getattr(response.choices[0], "finish_reason", None) == "length":
                # The output cap (reasoning included) cut the reply: name the cap so the fix is a setting, not a guess.
                logger.warning("%s reply cut at max_tokens=%d (schema %s): raise the cap or lower the reasoning effort", self.model, max_tokens, schema_name)
                raise LLMUnavailable(f"cut at max_tokens={max_tokens}: {content[:120]}") from exc
            raise LLMUnavailable(f"not JSON: {content[:200]}") from exc
        if provider:
            usage = {**usage, "provider": provider}      # recorded with each brief's usage: which upstream served it (a cache hit needs the same one)
        return (data if isinstance(data, dict) else {}), usage

    async def aclose(self) -> None:
        await self._client.close()


def _chars(messages: list[dict[str, Any]]) -> int:
    """Roughly how much text a request carried (the cost meter's hint for a stream that returned no usage). Never raises."""
    total = 0
    try:
        for message in messages:
            content = message.get("content")
            if isinstance(content, str):
                total += len(content)
            elif isinstance(content, list):
                total += sum(len(str(part.get("text") or "")) for part in content if isinstance(part, dict))
    except Exception:  # noqa: BLE001
        pass
    return total


class FailoverChat:
    """The director's chat: the primary model, then the fallback model when the primary is unavailable. Only
    `json` fails over (the talker races its fallback instead, see talker.py).

    No failover on a billing error (the same key serves both models), and the fallback gets only what is left of `total_budget_s` (None = its own
    timeout): the old 45 s + 45 s made a brief 90 s late and billed the whole prompt twice (audit 2026-12-10; a 27.9 s brief was used in 03bc5a6f)."""

    MIN_FALLBACK_S = 3.0        # a fallback call with less time left than this cannot finish; do not pay for it

    def __init__(self, primary, fallback, total_budget_s: float | None = None, clock=time.monotonic) -> None:
        self.clock = clock
        self.primary = primary
        self.fallback = fallback
        self.total_budget_s = total_budget_s

    @property
    def model(self) -> str | None:
        return getattr(self.primary, "model", None)

    async def json(self, messages, schema_name, schema, max_tokens: int = 3000):
        started = self.clock()
        try:
            return await self.primary.json(messages, schema_name, schema, max_tokens)
        except LLMBillingError:
            raise
        except LLMUnavailable:
            if self.fallback is None:
                raise
            if self.total_budget_s is None:
                return await self.fallback.json(messages, schema_name, schema, max_tokens)
            left = self.total_budget_s - (self.clock() - started)
            if left < self.MIN_FALLBACK_S:
                raise
            try:
                return await asyncio.wait_for(self.fallback.json(messages, schema_name, schema, max_tokens), timeout=left)
            except asyncio.TimeoutError as exc:
                raise LLMUnavailable("director fallback ran out of its budget") from exc

    async def warm_up(self, *args, **kwargs) -> bool:
        warm = getattr(self.primary, "warm_up", None)
        return bool(await warm(*args, **kwargs)) if callable(warm) else False

    def stream(self, *args, **kwargs):
        return self.primary.stream(*args, **kwargs)

    async def aclose(self) -> None:
        await self.primary.aclose()
        if self.fallback is not None:
            await self.fallback.aclose()


def fallback_chat(settings, http_client: httpx.AsyncClient | None = None, *, reasoning: str | None = None,
                  timeout_s: float = 30.0, session_id: str | None = None, temperature: float | None = None,
                  role: str = "fallback", on_usage: Any = None) -> OpenRouterChat | None:
    if not settings.interviewer_fallback_model:
        return None
    return OpenRouterChat(api_key=settings.openrouter_api_key, base_url=settings.openrouter_base_url,
                          model=settings.interviewer_fallback_model,
                          reasoning=settings.interviewer_fallback_reasoning if reasoning is None else reasoning,
                          timeout_s=timeout_s, http_client=http_client, session_id=session_id, temperature=temperature,
                          role=role, on_usage=on_usage)


def talker_chat(settings, http_client: httpx.AsyncClient | None = None, session_id: str | None = None, on_usage: Any = None) -> OpenRouterChat:
    return OpenRouterChat(api_key=settings.openrouter_api_key, base_url=settings.openrouter_base_url,
                          model=settings.interviewer_talker_model, reasoning=settings.interviewer_talker_reasoning,
                          timeout_s=30.0, http_client=http_client, session_id=session_id,
                          routing=talker_routing(settings.interviewer_talker_provider_order),
                          temperature=settings.interviewer_talker_temperature, sticky_provider=settings.interviewer_sticky_routing,
                          role="talker", on_usage=on_usage)


def director_chat(settings, http_client: httpx.AsyncClient | None = None, session_id: str | None = None, on_usage: Any = None) -> OpenRouterChat:
    return OpenRouterChat(api_key=settings.openrouter_api_key, base_url=settings.openrouter_base_url,
                          model=settings.interviewer_director_model, reasoning=settings.interviewer_director_reasoning,
                          timeout_s=settings.interviewer_director_timeout_seconds, http_client=http_client, session_id=session_id,
                          routing=talker_routing(settings.interviewer_director_provider_order),
                          temperature=settings.interviewer_director_temperature, sticky_provider=settings.interviewer_sticky_routing,
                          role="director", on_usage=on_usage)


def build_chats(settings, http_client: httpx.AsyncClient | None = None, *, session_id: str | None = None, on_usage: Any = None):
    """The talker, the talker's fallback (raced against it when it is slow; None if turned off) and the director, which
    fails over to its own copy of the fallback model. The worker and the simulator both use this.

    `on_usage(role, kind, usage)` (cost.CostMeter.on_model_usage) hears every request of every chat: roles "talker", "fallback" (the raced model)
    and "director" (both of its models: the role is who asked).

    With a `session_id` (and INTERVIEWER_STICKY_ROUTING on) each chat gets its own sticky-routing key, one per role: the talker, the
    director and the fallback send different prompts, so they must not share one provider's cache slot."""
    def key(role: str) -> str | None:
        return f"{session_id}:{role}" if session_id and settings.interviewer_sticky_routing else None

    director = FailoverChat(director_chat(settings, http_client, key("director"), on_usage=on_usage), fallback_chat(
        settings, http_client, reasoning=settings.interviewer_director_reasoning, timeout_s=settings.interviewer_director_timeout_seconds,
        session_id=key("director-fallback"), temperature=settings.interviewer_director_temperature, role="director", on_usage=on_usage),
        total_budget_s=settings.interviewer_director_total_budget_seconds)
    return (talker_chat(settings, http_client, key("talker"), on_usage=on_usage),
            fallback_chat(settings, http_client, session_id=key("fallback"), temperature=settings.interviewer_talker_temperature, on_usage=on_usage),
            director)
