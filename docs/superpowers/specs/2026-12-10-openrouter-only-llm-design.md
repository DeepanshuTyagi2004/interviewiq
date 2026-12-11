# OpenRouter-only LLM routing — design

Date: 2026-12-10. Status: approved by the owner on 2026-12-11, with Claude Haiku 5.5 in place of GPT-6 Luna (tie-break grader and backup model).

## Intent

Every LLM call in the project goes through OpenRouter, with the model chosen per task, and the cost per mock round
kept as low as possible. Gemini, Groq, Cloudflare Workers AI and the Google AI Studio (`LLM_*`) endpoint are no longer
used anywhere.

**Why now.** On 2026-12-10 the deployed prep for session `03bc5a6f` failed twice. Haiku 5.5 on OpenRouter was capped
at Groq's 3,500 output tokens, every playbook reply was cut off ("HTTP 200 but no salvageable JSON"), and
`ResearchLLMClient` then fell through silently to Groq, whose `openai/gpt-oss-120b` replies broke the playbook schema
(`branches.N.say` too short), and finally to Google. The silent multi-provider fallback hid the real fault and turned
one bad setting into a failed prep. The owner decided on 2026-12-02 that OpenRouter serves every LLM call; this
finishes that decision by removing the other providers from the code.

## Goals

- One LLM transport for non-live work: `OpenRouterClient` (`app/llm/openrouter_client.py`). The live interviewer and
  grading keep their existing OpenRouter client (`OpenRouterChat`, `app/interviewer/llm.py`).
- Models chosen by price and the capability a task needs, set in one place (`app/config.py`), overridable by env.
- Default model everywhere: `deepseek/deepseek-v4.1-flash-1017` ($0.045 in / $0.25 out per M tokens, 2026-12-10).
- A failure is visible: OpenRouter retries one backup model (its `models` fallback); if that also fails, the call
  raises and the feature reports its error. No silent switch to another provider.
- Grading records token usage per LLM call, so the cost of a round can be measured (today it cannot).

## Non-goals

- Changing prompts, schemas, scoring formulas, pass marks or any product behaviour.
- Changing the voice stack (Sarvam STT/TTS, Deepgram option, LiveKit turn detector). Those are not LLMs.
- Changing the decision gates (`DecisionsClient`, OpenRouter's Decisions API, `typesafe/jev-1.14`). They already
  go through OpenRouter.
- Prompt caching, batching or other cost work beyond the model choice and token logging.

## Anti-goals (a failure even if it "works")

- Any code path that can still reach Gemini, Groq, Cloudflare or `generativelanguage.googleapis.com`.
- A fallback that hides an OpenRouter failure (bad key, exhausted balance, bad model id) behind a different provider.
- Grader A and grader B on the same model family (they must stay independent; `apps/ai-service/docs/evaluation.md`).
- A cost increase anywhere: no task moves to a pricier model than it uses today.

## Constraints

- OpenRouter balance is about $9.17 (2026-12-10). Any paid verification is small and named up front.
- Local and deployed (Render `interviewiq-ai-service`, LiveKit Cloud worker) share Postgres and Atlas.
- The owner commits; implementation stays in the working tree (no auto-commit). Render deploys `main` on push.
- Test suites run only when the owner asks.
- Never edit ai-service `.py` files while prep runs are in flight locally (uvicorn `--reload` orphans them).
- The Render CLI cannot edit env vars: removing provider keys from the deployed service is a dashboard step for the
  owner.

## Approaches considered

1. **Config only.** Set `LLM_SMART_MODEL` to DeepSeek and blank the Groq/Gemini/Cloudflare/`LLM_API_KEY` env vars
   locally and on Render. Minutes of work, no code change, but the fallback code stays and returns the moment any of
   those keys is set again.
2. **Remove the other providers from the code (chosen by the owner).** One OpenRouter client, a model per task in
   one config table, the Groq/Gemini/Cloudflare/Google clients and the fallback chain deleted, the judge script moved
   to OpenRouter. Medium-sized: ~10 source files plus tests and docs.
3. **Keep the code, switch it off.** An `OPENROUTER_ONLY=true` flag that skips the other providers. Smaller than 2
   but keeps dead paths and a switch that can be flipped back.

The owner chose 2: it matches "OpenRouter for the whole project", removes the failure mode that broke deployed prep,
and leaves one place to change models later.

## Decisions (owner)

| Decision | Value |
| --- | --- |
| Transport | OpenRouter only, other providers removed from the code |
| Default model (fast and smart tiers) | `deepseek/deepseek-v4.1-flash-1017` |
| Grader A | `deepseek/deepseek-v4.1-flash-1017` |
| Grader B | `minimax/minimax-m3.1-flash` ($0.075 / $0.30; a different family; slow first token is fine for background grading) |
| Tie-break grader | `anthropic/claude-haiku-5.5` ($0.10 / $0.50; a third family; Sonnet 5.5 dropped; decided 2026-12-11) |
| Backup model for the fast and smart tiers | `anthropic/claude-haiku-5.5` (replaces `openai/gpt-6-luna`, same price; decided 2026-12-11) |

## Model table (after the change)

| Task | Setting | Model | Before |
|---|---| --- | --- |
| Resume, LinkedIn, research, briefs, question labels/enrich (fast tier) | `LLM_FAST_MODEL` | DeepSeek V4.1 Flash 1017 | same |
| Prep/blueprint, question content, profile scoring (smart tier) | `LLM_SMART_MODEL` | DeepSeek V4.1 Flash 1017 | Haiku 5.5 |
| OpenRouter backup model for both tiers | `LLM_FALLBACK_MODELS` | Haiku 5.5 | GPT-6 Luna |
| Live talker, director, addressed/conduct/change checks | `INTERVIEWER_TALKER_MODEL`, `INTERVIEWER_DIRECTOR_MODEL` | DeepSeek V4.1 Flash 1017 | same |
| Live latency-race fallback | `INTERVIEWER_FALLBACK_MODEL` | `z-ai/glm-5.3-flash` | same |
| Grading A / B / tie-break | `EVALUATION_MODEL`, `_B`, `_TIEBREAK_MODEL` | DeepSeek / MiniMax M3.1 Flash / Haiku 5.5 | Haiku / GPT-6 Luna / Sonnet 5.5 |
| Decision gates | `DECISIONS_MODEL` | `typesafe/jev-1.14` | same |
| Blueprint judge (dev script) | `--model` default | DeepSeek V4.1 Flash 1017 | Gemini direct |
| Rehearsal judge (dev script) | `JUDGE_MODEL` default | DeepSeek V4.1 Flash 1017 | Sonnet 5.5 |

The grading defaults change in `app/config.py` (today `EVALUATION_MODEL` defaults to DeepSeek and B/tie-break fall
back to it), in `.env.example`, and in the local `apps/ai-service/.env`, which overrides them today.

## What changes

**Removed** (code, settings, tests, docs):

- `app/llm/gemini_client.py`, `app/llm/cloudflare_client.py`, `app/llm/research_google.py`, `app/llm/chain.py`
  (`FallbackLLMClient`), `app/llm/research_quota.py` (the Groq per-minute ledger), and the Groq/Gemini/Cloudflare/
  Google stages of `app/llm/research_client.py`.
- The legacy `LLMClient` path on `LLM_BASE_URL` in `build_llm_client` / `build_resume_llm_client`
  (`app/llm/client.py`); `LLMClient` itself stays as the base class `OpenRouterClient` extends.
- Settings: `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL_NAME`, `GROQ_*`, `GEMINI_*`, `CLOUDFLARE_*`, `RESUME_LLM_MODEL`,
  `PREP_LLM_MODEL`, `INTERVIEW_LLM_MODEL`, the Groq stage budgets (`BLUEPRINT_GROQ_STAGE_SECONDS`,
  `PROFILE_SCORING_GROQ_STAGE_SECONDS`, `RESEARCH_GROQ_*`, `RESUME_FALLBACK_*`, `*_GEMINI_STAGE_FRACTION`) and
  `BLUEPRINT_MAX_OUTPUT_TOKENS` (Groq's 3,500 cap). Any of these still present in an env file must not crash startup
  (pydantic ignores unknown env vars today; keep it so).
- Tests that exist only for the removed providers: `tests/test_gemini_client.py`, `tests/test_groq_config.py`,
  `tests/test_cloudflare_config.py`, `tests/test_cloudflare_research_client.py`,
  `tests/test_research_prompt_too_large.py`, and the provider-chain cases in `tests/test_research_llm_client.py` and
  `tests/test_research_router_policy.py`.

**Changed:**

- `ResearchLLMClient` callers (research, blueprint, profile scoring, question content and enrich, resume) build an
  `OpenRouterClient` for their tier with their own output cap and deadline. Whether `ResearchLLMClient` survives as a
  thin wrapper or its callers use `OpenRouterClient` directly is the builder's call; the per-task output caps must
  survive.
- Output caps per task, OpenRouter only: blueprint 12,000 (`BLUEPRINT_OPENROUTER_MAX_OUTPUT_TOKENS`, added on
  2026-12-10, uncommitted, becomes the single blueprint cap), profile scoring 4,096, company context 1,024, question
  content 5,500 / 2,600 grounded, research 2,048, resume 8,192. These were sized for Haiku and Groq; DeepSeek may
  write more (reasoning tokens count against `max_tokens`), so the builder checks one real reply per stage against
  its cap (see Verification).
- `scripts/judge_blueprints.py --engine llm` uses OpenRouter (`OpenRouterChat` or `OpenRouterClient`) instead of
  `GeminiClient`; `--free-keys` goes.
- `scripts/rehearse_flow.py` default `JUDGE_MODEL` becomes DeepSeek (the flag stays).
- Grading (`app/evaluation/graders.py`, `pipeline.py`) stores `tokens` (prompt, completion) and `model` for each LLM
  call in the evaluation run, like blueprint runs do, so cost per round is measurable.
- `render.yaml`: remove `GEMINI_API_KEY`, `GROQ_API_KEY`, `LLM_API_KEY`, `LLM_MODEL_NAME`, `LLM_BASE_URL`; set
  `LLM_SMART_MODEL` and the three `EVALUATION_*` models to the values above.
- Docs: `app/llm/README.md`, `apps/ai-service/docs/evaluation.md` (model table), the blueprint spec's routing notes,
  the stale comments listed under "Stale references" below, and the OpenRouter paragraph of the root `CLAUDE.md`
  (the owner reviews that edit).

**Failure behaviour:** OpenRouter's `models` list retries the backup model on a model error. A fatal status
(400/401/402/403/404: bad model id, exhausted balance, bad key) raises at once, as today. Callers already handle
`LLMError`: prep marks the run failed (the API re-runs infrastructure failures twice an hour before the candidate
sees "we couldn't prepare"); resume parse and LinkedIn import return their existing error to the user.

## Stale references to fix while here

From the 2026-12-10 survey: `app/llm/client.py` module docstring (says Google AI Studio is the default),
`app/blueprint/llm.py` docstring (Gemini first, then Groq), the `config.py` comment "One routed call, Gemini
included", `app/interviewer/run.py:224` (says `conduct_chat` defaults to the director's chat; it is the talker's),
root `CLAUDE.md` line on "OpenAI-compatible LLM endpoints; LiveKit Agents + Deepgram", and `apps/web/CLAUDE.md`
mentions of "Deepgram+GPT+ElevenLabs".

## Deploy steps (owner)

1. Review and commit; push to `main` (Render rebuilds `interviewiq-ai-service`).
2. In the Render dashboard, delete `GEMINI_API_KEY`, `GROQ_API_KEY`, `LLM_API_KEY` (and the Cloudflare pair if set)
   on `interviewiq-ai-service`. Not strictly needed once the code ignores them, but no unused provider secrets stay
   around.
3. The LiveKit worker needs no change (already OpenRouter-only); redeploy it only if `app/interviewer/` changed.

## Verification

- Static: grep for `groq`, `gemini`, `cloudflare`, `generativelanguage`, `GeminiClient`, `research_google` in
  `apps/ai-service/app` and `scripts` returns nothing but historical notes.
- One real prep locally on DeepSeek (about 1¢), read in Intelligence → Interview prep: every stage completes, no
  "no salvageable JSON", each reply's completion tokens stay below its cap.
- One real grading run on an existing transcript (about 1-2¢): graders A and B complete on their models, tokens are
  recorded.
- Test suites only if the owner asks.

## Calls made in design (not owner decisions; the owner may overrule)

- **Research cache identity.** `app/research/gateway.py` `_routing_identity` / `_chain_identity` hash the provider
  chain into research cache keys. The identity becomes OpenRouter-only (`primary` = OpenRouter tier model and
  fallback models; no Groq/Cloudflare/Google chain). Existing research cache entries miss once and re-run lazily on
  DeepSeek (cheap). Test fixtures that embed the old identity are updated as test data; no paid re-recording.
- **Quality bar.** Straight switch to DeepSeek, as the owner chose; no judged benchmark gate. Verification is the one
  real prep plus one grading run below. Rollback is env-only: `LLM_SMART_MODEL` / `EVALUATION_MODEL*` set back to
  the old ids, no code change. `bench-blueprints.ts` + the judge stay available for a later quality audit.
- **Versions.** `EVAL_VERSION`, `EVAL_WEIGHTS_VERSION` and the profile-scoring rules versions stay: no formula,
  weight or prompt changes. Each evaluation run and blueprint run records the model per LLM call, which is what makes
  a model change traceable. A dispute re-check still never lowers a score.
- **Grading backups.** Grading calls (`OpenRouterChat`, `EVAL_ROUTING`) send no `models` list, so a grader never
  falls back to another model family; OpenRouter only moves between hosts of the same model
  (`allow_fallbacks: true`). That stays. `LLM_FALLBACK_MODELS` applies to the fast/smart tiers only.
- **Grading parameters.** Grading sends `require_parameters`, a JSON schema and `reasoning` (the director's level).
  `minimax/minimax-m3.1-flash` and `deepseek/deepseek-v4.1-flash-1017` both list `structured_outputs`,
  `response_format` and `reasoning` on OpenRouter (checked 2026-12-10), so no routing change is needed.
- **Judge model.** `judge_blueprints.py` defaults to DeepSeek; `--model` keeps a stronger judge available per audit.
- **Price check for the anti-goal.** Prices on 2026-12-10 per M tokens (in/out): DeepSeek V4.1 Flash 1017
  $0.045/$0.25, MiniMax M3.1 Flash $0.075/$0.30, GPT-6 Luna $0.10/$0.50, Haiku 5.5 $0.10/$0.50, Sonnet 5.5 $2/$10,
  GLM 5.3 Flash $0.105/$0.34. Every move in the model table is to an equal or cheaper model.
- Docstring-only mentions of Gemini/Groq (`app/gates/judge.py`, `app/research/cli.py`) are cleaned with the stale
  references.

## Left to the builder

- Whether `ResearchLLMClient` stays as a thin OpenRouter wrapper or callers use `OpenRouterClient` directly.
- Reasoning settings for DeepSeek on structured stages (OpenRouter `reasoning` field; none is sent today), chosen so
  replies fit their caps; record the choice.
- How tests that used the provider chain are rewritten around OpenRouter (fakes, not network).
- Order of the work, provided no commit leaves a call path broken.
