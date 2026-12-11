"""Repro for the malformed answer-key review reply (spec 2026-12-11-prep-speed, section 5, Task 7).

  pnpm exec dotenvx run -q -- .venv/bin/python scripts/repro_key_review.py --reasoning ""
  pnpm exec dotenvx run -q -- .venv/bin/python scripts/repro_key_review.py --reasoning low

Sends P.dsa_key_review for a stored key N times (default 5) straight to OpenRouter, with the payload the review
client builds (model, folded user turn, temperature, max_tokens, `models`, `reasoning` when set), and prints the raw
reply fields per call. Reads Mongo only; never prints the key or the prompt.
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
import time

import httpx

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.blueprint import prompts as P  # noqa: E402
from app.blueprint import store  # noqa: E402
from app.blueprint.llm import build_review_llm  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.db import mongo  # noqa: E402
from app.llm.client import parse_json  # noqa: E402

SLUGS = ("expression-add-operators", "longest-mountain-in-array")


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reasoning", default="")
    ap.add_argument("--calls", type=int, default=5)
    args = ap.parse_args()
    settings = get_settings().model_copy(update={"blueprint_review_reasoning": args.reasoning})
    await mongo.connect(settings)
    problem = key = None
    for slug in SLUGS:
        docs = await store.answer_keys_for("dsa", slug)
        if docs:
            problem = await store.bank_problem("dsa", slug)
            doc = docs[0]
            key = doc.get("key") or doc.get("answer_key")
            print(f"slug={slug} stored_keys={len(docs)} review_state={doc.get('review_state')} doc_fields={sorted(doc)}")
            break
    if not problem or not key:
        print("no stored key for either slug")
        await mongo.close()
        return
    client = build_review_llm(settings)
    payload = {"model": client._model,
               "messages": [{"role": "user", "content": f"{P.KEY_REVIEW_SYSTEM}\n\n{P.dsa_key_review(problem, key)}"}],
               "temperature": 0.2, **client._extra_payload()}
    print(f"model={client._model} reasoning_setting={args.reasoning!r} sent_reasoning={payload.get('reasoning')} "
          f"max_tokens={payload.get('max_tokens')} fallbacks={payload.get('models')}")
    headers = {"Authorization": f"Bearer {client._keys[0]}"}
    async def one(i: int):
        t0 = time.monotonic()
        try:
            async with httpx.AsyncClient(timeout=settings.openrouter_timeout_seconds) as h:
                r = await h.post(client._url, json=payload, headers=headers)
        except Exception as exc:
            return f"{i} transport_error={type(exc).__name__} latency={time.monotonic()-t0:.1f}s"
        lat = time.monotonic() - t0
        if r.status_code != 200:
            return f"{i} http={r.status_code} latency={lat:.1f}s body={r.text[:200]!r}"
        body = r.json()
        ch = (body.get("choices") or [{}])[0]
        msg = ch.get("message") or {}
        content = msg.get("content")
        usage = body.get("usage") or {}
        rt = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens")
        reasoning = msg.get("reasoning")
        try:
            parsed = "ok" if isinstance(content, str) and parse_json(content) is not None else "fail"
        except Exception as exc:
            parsed = f"fail({type(exc).__name__})"
        return (f"{i} latency={lat:.1f}s finish={ch.get('finish_reason')} native={ch.get('native_finish_reason')} "
                f"content={'null' if content is None else ('empty' if not str(content).strip() else len(content))} "
                f"completion_tok={usage.get('completion_tokens')} reasoning_tok={rt} "
                f"reasoning_chars={len(reasoning) if isinstance(reasoning, str) else None} "
                f"provider={body.get('provider')} model={body.get('model')} cost={usage.get('cost')} parse={parsed}")
    for line in await asyncio.gather(*[one(i + 1) for i in range(args.calls)]):
        print(line)
    await client.aclose()
    await mongo.close()


if __name__ == "__main__":
    asyncio.run(main())
