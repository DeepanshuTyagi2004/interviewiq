"""Where the cost meter hears model usage (audit 2026-12-12, C1 and C9): every request of every chat reports through `OpenRouterChat.on_usage`,
a stream closed before its end is reported as unfinished and its HTTP stream is closed, the talker's race records the loser, and the director's
request is asked with the configured cap and a compact schema outline. No network: an httpx mock transport or fakes."""
import asyncio
import json
import logging

import httpx
import pytest

from app.config import Settings
from app.interviewer import prompts
from app.interviewer.cost import CostMeter
from app.interviewer.llm import LLMUnavailable, OpenRouterChat, build_chats
from app.interviewer.prompts import BRIEF_OUTLINE, BRIEF_SCHEMA, director_prefix_messages, director_system_text, schema_outline
from app.interviewer.talker import Pacing
from tests.interviewer.fakes import say
from tests.interviewer.fixtures import blueprint, context
from tests.interviewer.test_llm import _chunk, _json_reply, _sse
from tests.interviewer.test_talker import collect, make

USAGE = {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15, "cost": 0.0002}


def _metered(handler, role="talker"):
    heard: list[tuple[str, str, dict]] = []
    chat = OpenRouterChat(api_key="k", base_url="https://openrouter.test/api/v1", model="m", reasoning="none", timeout_s=5, role=role,
                          on_usage=lambda r, kind, usage: heard.append((r, kind, usage)),
                          http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    return chat, heard


def _stream_handler(request: httpx.Request) -> httpx.Response:
    body = _sse(_chunk({"role": "assistant", "content": "One. "}), _chunk({"content": "Two."}, finish="stop"), _chunk(usage=USAGE))
    return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=body)


def test_a_stream_read_to_its_end_reports_its_usage_once_under_the_chats_role():
    chat, heard = _metered(_stream_handler)

    async def go():
        return [e async for e in chat.stream([{"role": "user", "content": "hi"}])]

    events = asyncio.run(go())
    assert events[-1].kind == "done"
    assert [(r, k) for r, k, _ in heard] == [("talker", "call")] and heard[0][2]["cost"] == 0.0002


def test_a_stream_closed_before_its_end_is_reported_as_unfinished_with_the_prompt_size_and_never_as_a_call():
    chat, heard = _metered(_stream_handler, role="fallback")

    async def go():
        stream = chat.stream([{"role": "system", "content": "x" * 400}, {"role": "user", "content": [{"type": "text", "text": "y" * 100}]}])
        first = await stream.__anext__()
        await stream.aclose()                       # what the talker does to the loser of its race, and to a reply the candidate cut
        return first

    assert asyncio.run(go()).text == "One. "
    assert heard == [("fallback", "unfinished", {"prompt_chars": 500})]


def test_an_abandoned_stream_closes_its_http_response_so_the_provider_stops_generating():
    closed = []

    class Response:
        def __aiter__(self):
            return self

        async def __anext__(self):
            await asyncio.sleep(3600)

        async def close(self):
            closed.append(True)

    chat, heard = _metered(_stream_handler)

    async def create(**kwargs):
        return Response()
    chat._client.chat.completions.create = create

    async def go():
        async def read():
            async for _ in chat.stream([{"role": "user", "content": "hi"}]):
                pass
        task = asyncio.create_task(read())
        await asyncio.sleep(0.01)
        task.cancel()                                # cancelled while waiting for the first token
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(go())
    assert closed == [True] and [k for _, k, _ in heard] == ["unfinished"]


def test_a_request_that_fails_reports_nothing():
    chat, heard = _metered(lambda request: httpx.Response(502, json={"error": {"message": "upstream"}}))

    async def go():
        return [e async for e in chat.stream([{"role": "user", "content": "hi"}])]

    with pytest.raises(LLMUnavailable):
        asyncio.run(go())
    assert heard == []


def test_a_json_call_reports_its_usage_even_when_the_reply_does_not_parse_and_a_cut_reply_names_the_cap(caplog):
    replies = iter([_json_reply(), {**_json_reply(content='{"goal": "pro'), "choices": [{"index": 0, "finish_reason": "length",
                                                                                         "message": {"role": "assistant", "content": '{"goal": "pro'}}]}])
    chat, heard = _metered(lambda request: httpx.Response(200, json=next(replies)), role="director")

    async def go():
        ok = await chat.json([{"role": "user", "content": "x"}], "brief", {"type": "object"}, 2000)
        with caplog.at_level(logging.WARNING, logger="app.interviewer.llm"), pytest.raises(LLMUnavailable, match="cut at max_tokens=2000"):
            await chat.json([{"role": "user", "content": "x"}], "brief", {"type": "object"}, 2000)
        return ok

    data, _ = asyncio.run(go())
    assert data == {"goal": "g"}
    assert [(r, k) for r, k, _ in heard] == [("director", "call"), ("director", "call")]      # the cut reply was billed too
    assert "max_tokens=2000" in caplog.text


def test_a_warm_up_reports_as_a_warm_up_and_a_failing_sink_never_breaks_a_request():
    chat, heard = _metered(lambda request: httpx.Response(200, json=_json_reply()))
    assert asyncio.run(chat.warm_up([{"role": "system", "content": "prefix"}])) is True
    assert [(r, k) for r, k, _ in heard] == [("talker", "warm_up")]

    def broken(role, kind, usage):
        raise RuntimeError("meter down")
    chat.on_usage = broken
    data, _ = asyncio.run(chat.json([{"role": "user", "content": "x"}], "brief", {"type": "object"}))
    assert data == {"goal": "g"}


def test_every_chat_of_a_round_reports_to_one_meter_under_its_own_role_and_the_checks_copy_shares_the_talkers_client():
    meter = CostMeter()
    talker, fallback, director = build_chats(Settings(_env_file=None, OPENROUTER_API_KEY="k"), session_id="s1", on_usage=meter.on_model_usage)
    assert (talker.role, fallback.role, director.primary.role, director.fallback.role) == ("talker", "fallback", "director", "director")
    checks = talker.with_role("checks")
    assert checks.role == "checks" and talker.role == "talker" and checks._client is talker._client and checks.model == talker.model
    for chat in (talker, fallback, director.primary, checks):
        chat._meter("call", USAGE)
    assert {role: t["calls"] for role, t in meter.usage()["models"].items()} == {"talker": 1, "fallback": 1, "director": 1, "checks": 1}
    assert build_chats(Settings(_env_file=None, OPENROUTER_API_KEY="k"))[0].on_usage is None      # the simulators pass no meter


# ---------------------------------------------------------------- C9: the talker's race

FAST = Pacing(hedge_after_s=0.05, filler_after_s=(0.06, 0.16, 0.3, 0.45), deadline_s=0.7, retry_gap_s=0.01)


def test_the_loser_of_the_race_is_recorded_on_the_turn_apart_from_the_failed_attempts():
    turn, *_ = make(["hang"], fallback=[("delay", 0.08, say("Back with you."))], pacing=FAST)
    asyncio.run(collect(turn))
    assert turn.last.model == "fallback" and turn.last.hedged
    assert [(r["model"], r["opened"]) for r in turn.last.raced_out] == [("primary", False)]      # it had sent its prompt and said nothing
    assert turn.last.raced_out[0]["ms"] >= 50
    assert all(a["ok"] for a in turn.last.attempts)                                               # a loser is not a failure


def test_a_turn_with_no_race_records_no_loser():
    turn, *_ = make([say("Straight away.")], fallback=[say("Never asked.")], pacing=FAST)
    asyncio.run(collect(turn))
    assert turn.last.raced_out == [] and not turn.last.hedged


# ---------------------------------------------------------------- C2: the director's request

def test_the_compact_outline_names_every_property_and_enum_value_of_the_brief_schema():
    assert BRIEF_OUTLINE == schema_outline(BRIEF_SCHEMA) and len(BRIEF_OUTLINE) < len(json.dumps(BRIEF_SCHEMA)) / 2
    defs = BRIEF_SCHEMA.get("$defs", {})

    def walk(node):
        if not isinstance(node, dict):
            return
        if "$ref" in node:
            walk(defs[node["$ref"].split("/")[-1]])
        for name, sub in (node.get("properties") or {}).items():
            assert f'"{name}"' in BRIEF_OUTLINE, name
            walk(sub)
        for value in node.get("enum") or []:
            assert f'"{value}"' in BRIEF_OUTLINE, value
        walk(node.get("items"))
    walk(BRIEF_SCHEMA)
    assert '"for_position": int (required)' in BRIEF_OUTLINE


def test_the_schema_goes_into_the_prompt_once_as_the_outline_and_the_full_setting_restores_the_old_text(monkeypatch):
    bp = blueprint()
    compact, full = director_system_text(bp, "compact"), director_system_text(bp, "full")
    assert compact.endswith(BRIEF_OUTLINE) and json.dumps(BRIEF_SCHEMA) not in compact
    assert full.endswith("Reply with JSON matching this schema (for_position is required):\n" + json.dumps(BRIEF_SCHEMA))
    assert compact[: -len(BRIEF_OUTLINE)].rsplit("\n\n", 1)[0] == full[: -len(json.dumps(BRIEF_SCHEMA))].rsplit("\n\n", 1)[0]      # nothing else differs
    assert len(full) - len(compact) > 2000
    monkeypatch.setattr(prompts, "DIRECTOR_SCHEMA_STYLE", "full")
    assert director_prefix_messages(bp, context())[0]["content"] == full
    monkeypatch.setattr(prompts, "DIRECTOR_SCHEMA_STYLE", "compact")
    assert director_prefix_messages(bp, context())[0]["content"] == compact
    assert director_prefix_messages(bp, context()) == director_prefix_messages(bp, context())      # still a stable, cacheable prefix (invariant 37)


def test_the_director_settings_default_to_a_2000_token_cap_and_the_compact_outline():
    s = Settings(_env_file=None)
    assert s.interviewer_director_max_tokens == 2000 and s.interviewer_director_schema_in_prompt == "compact"
    assert s.interviewer_fallback_race_after_seconds is None and s.interviewer_wait_for_candidate_seconds == 180.0
    assert s.interviewer_voice_cache is False
    with pytest.raises(Exception):
        Settings(_env_file=None, INTERVIEWER_DIRECTOR_MAX_TOKENS="100")          # below what a brief needs
