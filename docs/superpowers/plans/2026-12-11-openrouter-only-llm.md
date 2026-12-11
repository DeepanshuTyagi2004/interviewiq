# OpenRouter-only LLM Routing Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every LLM call in `apps/ai-service` goes through OpenRouter, and no code path can reach Groq, Gemini, Cloudflare Workers AI or Google AI Studio.

**Architecture:** `OpenRouterClient` becomes the only non-live transport and gains a per-call deadline. The builders in `app/llm/client.py` return it for every task with that task's tier, output cap and deadline. `ResearchLLMClient`, the four other provider modules, their settings and their tests are deleted. A static test keeps the removed providers out.

**Tech Stack:** Python 3.11, FastAPI, pydantic-settings, httpx, pytest. All paths below are relative to `apps/ai-service/` unless they start with another top-level folder.

**Spec:** `docs/superpowers/specs/2026-12-10-openrouter-only-llm-design.md` (approved 2026-12-11).

## Global Constraints

- Default model for the fast and smart tiers: `deepseek/deepseek-v4.1-flash-1017`.
- Backup model for both tiers (`LLM_FALLBACK_MODELS`): `anthropic/claude-haiku-5.5`.
- Grader A `deepseek/deepseek-v4.1-flash-1017`, grader B `minimax/minimax-m3.1-flash`, tie-break `anthropic/claude-haiku-5.5`.
- Output caps: blueprint 12000, profile scoring 4096, question labels 1024, question content 5500 and 2600 grounded, research 2048, resume 8192.
- No prompt, schema, scoring formula, pass mark, `EVAL_VERSION` or `EVAL_WEIGHTS_VERSION` change.
- The live interviewer (`app/interviewer/`), the decision gates (`app/llm/decisions.py`) and the voice stack are not touched.
- An unknown env var must never crash startup (`Settings` keeps `extra="ignore"`).
- Nothing is committed: the owner commits. Leave every change in the working tree.
- Tests are written in every task. They are run only if the owner allowed test runs at handoff; when not allowed, skip each "Run" step and say so in the task report.
- Local env files are dotenvx-encrypted. Never read or print `.env.keys`. Plain `.venv/bin/python -m pytest` needs no env file.
- A repeated Read of one file may return only line 1 in this environment: read with `cat`, `sed -n` or an explicit offset and limit.

## Review Focus

1. `OPENROUTER_API_KEY` unset: the service still starts, and each LLM feature fails with `LLMError("OPENROUTER_API_KEY is not set.")` (test in Task 1).
2. An env file that still sets `GROQ_API_KEY`, `GEMINI_API_KEY`, `CLOUDFLARE_API_TOKEN` or `LLM_API_KEY`: `Settings()` loads and ignores them (test in Task 5).
3. Exhausted balance (HTTP 402): the blueprint call raises at once with no sleep and no retry (test in Task 2).
4. A reply cut off at its cap ("HTTP 200 but no salvageable JSON"): retried as transient, then raised; no other provider is tried (test in Task 2).
5. A research cache entry or recorded fixture written under the old routing identity: a cache miss, never a crash (test in Task 3).

---

### Task 1: OpenRouter client deadline and the builders

**Files:**
- Modify: `app/llm/openrouter_client.py`
- Modify: `app/llm/client.py:334-401` (the builders), `:145-155` (constructor message and provider naming)
- Modify: `app/config.py` (two new settings)
- Test: `tests/llm/test_openrouter_builders.py` (create)

**Interfaces:**
- Produces:
  - `OpenRouterClient(settings: Settings, *, tier: str, max_output_tokens: int | None = None, deadline_seconds: float | None = None)`. `complete_full` raises `LLMError("OpenRouter deadline exceeded after {n:.0f}s")` when the whole call, retries included, passes `deadline_seconds`.
  - `build_task_llm_client(settings, tier, *, max_output_tokens=None, deadline_seconds=None) -> LLMClient`. Never returns `None`; raises `LLMError("OPENROUTER_API_KEY is not set.")`.
  - `build_llm_client(settings, *, tier="fast") -> LLMClient` (the `model` parameter is removed).
  - `build_research_llm_client(settings)`: fast, cap `settings.research_max_output_tokens`, deadline `settings.research_llm_deadline_seconds`.
  - `build_profile_scoring_llm_client(settings, *, max_output_tokens=None)`: smart, cap `max_output_tokens or settings.profile_scoring_max_output_tokens`, deadline `settings.profile_scoring_llm_deadline_seconds`.
  - `build_resume_llm_client(settings)`: fast, cap `settings.resume_max_output_tokens`, deadline `settings.resume_deadline_seconds`.
  - Settings: `resume_max_output_tokens` (`RESUME_MAX_OUTPUT_TOKENS`, 8192) and `resume_deadline_seconds` (`RESUME_DEADLINE_SECONDS`, default = today's `resume_fallback_deadline_seconds` default 65.0 plus today's `resume_primary_stage_seconds` default).

- [ ] **Step 1: Write the failing tests** in `tests/llm/test_openrouter_builders.py`, using `Settings(_env_file=None, EXA_API_KEY="x", MONGODB_URL="mongodb://localhost", INTERNAL_API_KEY="x", OPENROUTER_API_KEY="k")` and `httpx.MockTransport` for the network:

```python
def test_every_builder_returns_an_openrouter_client_with_its_cap():
    # build_research_llm_client -> tier fast, max_tokens 2048
    # build_profile_scoring_llm_client -> tier smart, max_tokens 4096
    # build_resume_llm_client -> tier fast, max_tokens 8192
    # assert isinstance(client, OpenRouterClient) and client._extra_payload()["max_tokens"] == cap

def test_backup_model_is_sent_as_models():
    # default settings: _extra_payload()["models"] == ["deepseek/deepseek-v4.1-flash-1017", "anthropic/claude-haiku-5.5"]
    # (this assertion passes only after Task 5 changes the defaults; until then set LLM_FALLBACK_MODELS in the test)

def test_missing_key_raises_llm_error_from_every_builder():
    # OPENROUTER_API_KEY="" -> each of the five builders raises LLMError matching "OPENROUTER_API_KEY is not set."

def test_deadline_ends_a_hung_call():
    # transport that sleeps 5 s, deadline_seconds=0.05 -> LLMError matching "deadline exceeded"

def test_fatal_status_raises_without_retry():
    # transport returns 402 -> LLMError, exactly one request made
```

- [ ] **Step 2: Run** `.venv/bin/python -m pytest tests/llm/test_openrouter_builders.py -q`. Expected: FAIL (unknown `deadline_seconds`, builders return other types).
- [ ] **Step 3: Implement** the deadline in `OpenRouterClient.complete_full` with `asyncio.timeout`, mapping `TimeoutError` to the `LLMError` above. Rewrite the five builders as listed; delete the legacy `LLMClient(base_url=settings.llm_base_url, ...)` branch and the `FallbackLLMClient` branch. In `LLMClient.__init__` change the empty-key message to `"No LLM API key is set. Refusing to start."` and drop the host-to-provider guess (`provider or "openai-compatible"`). Add the two settings. Do not delete any other setting or module yet.
- [ ] **Step 4: Run** the same command. Expected: PASS.

### Task 2: Move every caller to the builders

**Files:**
- Modify: `app/blueprint/llm.py:1-70`, `app/jobs/question_collection.py:34-41`, `app/questions/content/generate.py:41-49`, `app/linkedin/api.py:57`, `app/api/routes.py:23,94,156`, `app/jobs/brief_generation.py:553-554`, `app/resume/tracked_parse.py:63-64`, `app/research/wiring.py:10`
- Test: `tests/blueprint/test_llm_retry.py`, `tests/test_question_content_generate.py`, `tests/test_question_collection_job.py`, `tests/test_resume_tracked_parse.py`, `tests/test_linkedin_import.py`

**Interfaces:**
- Consumes: Task 1's builders.
- Produces: `build_blueprint_llm(settings)` returns `build_task_llm_client(settings, "smart", max_output_tokens=settings.blueprint_openrouter_max_output_tokens, deadline_seconds=settings.blueprint_deadline_seconds)`. No file outside `app/llm/` imports `app.llm.research_client` after this task.

- [ ] **Step 1: Rewrite `tests/blueprint/test_llm_retry.py`** around OpenRouter error texts (read the `last_error` strings in `app/llm/client.py` and use them verbatim). Required cases:

```python
def test_cut_off_reply_is_retried_then_raised():      # "HTTP 200 but no salvageable JSON": blueprint_transient_retries retries, then LLMError
def test_transport_error_is_retried():               # "transport error (ReadTimeout)"
def test_rate_limit_waits_at_most_twice():           # a 429 text: at most 2 quota waits whatever blueprint_quota_retries says
def test_exhausted_balance_raises_at_once():         # an HTTP 402 text: zero sleeps (patch asyncio.sleep and assert not called)
def test_deadline_is_not_retried():                  # "OpenRouter deadline exceeded after 600s": raised at once
```

Delete `test_with_gemini_out_of_credit_the_free_tier_gets_its_full_patience`.

- [ ] **Step 2: Run** `.venv/bin/python -m pytest tests/blueprint/test_llm_retry.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement.** In `app/blueprint/llm.py`: `_TRANSIENT_MARKERS` lists only texts `LLMClient` can raise; `_complete` loses `gemini_on` and `gemini_out` and uses `quota_budget = min(settings.blueprint_quota_retries, 2)`; fix the module docstring. In the other files replace each `ResearchLLMClient(...)` with `build_task_llm_client`:
  - `question_collection.py` local builder: tier `"fast"`, cap 1024, deadline `settings.question_content_deadline_seconds`.
  - `generate.py`: tier `"smart"`, cap `question_content_grounded_max_output_tokens if grounded else question_content_max_output_tokens`, same deadline.
  - `linkedin/api.py`: `build_llm_client(settings)`.
  - `brief_generation.py` `models.extract` and `models.aggregate`: `settings.llm_fast_model`.
  - `tracked_parse.py` `model`: `settings.llm_fast_model`.
- [ ] **Step 4: Update the other four test files** so their fakes and settings no longer name a removed provider (`"groq/test"` becomes `"openrouter/test"`, groq error strings become OpenRouter texts with the same meaning). Change no assertion about product behaviour.
- [ ] **Step 5: Run** `.venv/bin/python -m pytest tests/blueprint tests/test_question_content_generate.py tests/test_question_collection_job.py tests/test_resume_tracked_parse.py tests/test_resume_parse.py tests/test_linkedin_import.py -q`. Expected: PASS.

### Task 3: Research cache identity and redaction

**Files:**
- Modify: `app/research/gateway.py:63-103,195-197`, `app/research/trace/redact.py:18-27`
- Test: `tests/research/test_gateway.py`, `tests/research/test_redact.py`

**Interfaces:**
- Produces: `_routing_identity(settings) -> dict` returning exactly `{"primary": {"provider": "openrouter", "model": settings.llm_fast_model, "fallback_models": list(settings.llm_fallback_models), "base_url": _endpoint_identity(settings.openrouter_base_url)}}`. `_chain_identity` is deleted. The trace request never carries a `routing` key (the `routed` branch goes).

- [ ] **Step 1: Rewrite the nine provider tests** in `tests/research/test_gateway.py` (lines 193-340) and the `_settings` helper as:

```python
def test_routing_identity_is_openrouter_only():       # exact dict above
def test_identity_changes_with_model_and_backup_but_not_with_the_key():
def test_cache_entry_under_an_old_identity_is_a_miss():   # store a record keyed with {"primary": {"provider": "groq", ...}}; the call re-asks and does not raise
def test_recorded_fixture_under_an_old_identity_does_not_replay():   # replay mode reports the missing fixture the way it does today for an unknown key
def test_cache_without_provenance_does_not_claim_the_current_primary():   # keep, unchanged in meaning
```

In `tests/research/test_redact.py` replace the Groq and Cloudflare tests with one asserting `OPENROUTER_API_KEY` is redacted in nested payloads and errors.

- [ ] **Step 2: Run** `.venv/bin/python -m pytest tests/research/test_gateway.py tests/research/test_redact.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** the identity, delete `_chain_identity`, drop the `routed` branch, and remove `CLOUDFLARE_API_TOKEN`, `GROQ_API_KEY#n` and `LLM_API_KEY` from the redaction names.
- [ ] **Step 4: Update test fixtures** under `tests/research/` that embed the old identity, as test data only. No paid re-recording.
- [ ] **Step 5: Run** `.venv/bin/python -m pytest tests/research -q`. Expected: PASS.

### Task 4: Dev scripts on OpenRouter

**Files:**
- Modify: `scripts/judge_blueprints.py:1-12,33,174,277-312`, `scripts/rehearse_flow.py:172`
- Test: `tests/test_judge_blueprints_script.py` (create, or extend the existing judge test if one exists)

**Interfaces:**
- Produces: `judge_blueprints.py --engine llm` builds one `OpenRouterChat` per `--model` (same construction as `build_eval_chats` in `app/evaluation/graders.py:67-76`, `routing=EVAL_ROUTING`, `temperature=None`, timeout 240 s). `--model` default `deepseek/deepseek-v4.1-flash-1017`; `--free-keys` is removed and exits with a usage error if passed. `rehearse_flow.py` `JUDGE_MODEL = "deepseek/deepseek-v4.1-flash-1017"`.

- [ ] **Step 1: Write the failing test:** importing `scripts/judge_blueprints.py` does not import `app.llm.gemini_client`; the default model list is `["deepseek/deepseek-v4.1-flash-1017"]`; `--free-keys` raises `SystemExit`.
- [ ] **Step 2: Run** it. Expected: FAIL.
- [ ] **Step 3: Implement.** `judge()` takes `list[OpenRouterChat]`; keep its prompt and output shape unchanged. Update the header usage text.
- [ ] **Step 4: Run** it. Expected: PASS.

### Task 5: Delete the other providers

**Files:**
- Delete: `app/llm/gemini_client.py`, `app/llm/cloudflare_client.py`, `app/llm/research_google.py`, `app/llm/research_client.py`, `app/llm/research_quota.py`, `app/llm/chain.py`
- Delete: `tests/test_gemini_client.py`, `tests/test_groq_config.py`, `tests/test_cloudflare_config.py`, `tests/test_cloudflare_research_client.py`, `tests/test_research_prompt_too_large.py`, `tests/test_research_llm_client.py`, `tests/test_research_router_policy.py`
- Modify: `app/config.py:84-170,198-214,231-233,363-379,396-401,428-453`, `tests/conftest.py:9-18`, `tests/test_config.py:5-10`, `tests/research/test_research_config.py:27-31`, `tests/test_profile_scoring_assessment.py:196`
- Test: `tests/test_openrouter_only.py` (create)

**Interfaces:**
- Consumes: Tasks 1-4 (nothing imports the deleted modules).
- Produces: settings removed: `llm_api_keys`, `llm_model`, `llm_base_url`, `llm_timeout_seconds`, `resume_llm_model`, every `groq_*`, `gemini_*`, `cloudflare_*`, `research_groq_stage_seconds`, `research_google_timeout_seconds`, `research_groq_tpm`, `research_groq_rpm`, `profile_scoring_groq_stage_seconds`, `profile_scoring_gemini_stage_fraction`, `question_content_groq_stage_seconds`, `blueprint_groq_stage_seconds`, `blueprint_max_output_tokens`, `resume_fallback_deadline_seconds`, `resume_fallback_max_output_tokens`, `resume_primary_stage_seconds`, with their validators. Defaults changed: `llm_smart_model = "deepseek/deepseek-v4.1-flash-1017"`, `llm_fallback_models = ["anthropic/claude-haiku-5.5"]`, `evaluation_model_b = "minimax/minimax-m3.1-flash"`, `evaluation_tiebreak_model = "anthropic/claude-haiku-5.5"`. `blueprint_parallel` returns `self.blueprint_concurrency`.

- [ ] **Step 1: Write `tests/test_openrouter_only.py`:**

```python
FORBIDDEN = re.compile(r"groq|gemini|cloudflare|generativelanguage", re.I)

def test_no_removed_provider_is_named_in_code():
    # every *.py under app/ and scripts/: no line matches FORBIDDEN (comments and docstrings included)

def test_old_provider_env_vars_are_ignored(monkeypatch):
    # set GROQ_API_KEY, GEMINI_API_KEY, CLOUDFLARE_API_TOKEN, CLOUDFLARE_ACCOUNT_ID, LLM_API_KEY, LLM_BASE_URL -> Settings(_env_file=None, ...) loads
    # and has none of the attributes groq_api_keys, gemini_api_keys, cloudflare_api_token, llm_api_keys

def test_model_defaults():
    # llm_fast_model == llm_smart_model == evaluation_model == "deepseek/deepseek-v4.1-flash-1017"
    # llm_fallback_models == ["anthropic/claude-haiku-5.5"]
    # evaluation_model_b == "minimax/minimax-m3.1-flash"; evaluation_tiebreak_model == "anthropic/claude-haiku-5.5"
```

- [ ] **Step 2: Run** `.venv/bin/python -m pytest tests/test_openrouter_only.py -q`. Expected: FAIL.
- [ ] **Step 3: Delete** the six modules and seven test files. Remove the settings and validators. Clean every comment and docstring the static test flags (`app/blueprint/pipeline.py:115`, `app/gates/judge.py:3`, `app/profile_scoring/assess.py:33,305`, `app/questions/content/generate.py:4,41`, `app/research/cli.py:12`, `app/llm/client.py` docstring, `app/evaluation/graders.py:63-70` wording stays accurate for the new models), rewording to describe what the code does now. Fix `app/interviewer/run.py:224` (`conduct_chat` defaults to the talker's chat).
- [ ] **Step 4: Update the tests' env bootstrap.** In `tests/conftest.py` and `tests/test_config.py::_base_env` drop `LLM_API_KEY`, `LLM_MODEL_NAME` and the `GEMINI_API_KEY` blank; keep the `OPENROUTER_API_KEY` and `DEEPGRAM_API_KEY` blanks. Remove the four Groq and Google parametrize rows in `tests/research/test_research_config.py`.
- [ ] **Step 5: Run** `.venv/bin/python -m pytest tests/test_openrouter_only.py tests/test_config.py tests/research tests/llm -q`. Expected: PASS.
- [ ] **Step 6: Run** `.venv/bin/python -c "import app.main"` from `apps/ai-service` with `EXA_API_KEY=x MONGODB_URL=mongodb://localhost INTERNAL_API_KEY=x` set. Expected: no import error.

### Task 6: Grading models, deploy config and docs

**Files:**
- Modify: `app/evaluation/graders.py:63-70,88-114`, `apps/ai-service/.env.example:17-31,74-111,150-160,185-189`, `render.yaml:96-113`, `infra/.env.example:98-101`, `infra/docker-compose.yml:11,87-90`, `infra/README.md:37`
- Modify docs: `app/llm/README.md`, `app/README.md:10,50`, `app/blueprint/README.md:27`, `apps/ai-service/README.md`, `apps/ai-service/docs/evaluation.md` (model table), `apps/ai-service/docs/question-bank.md`, `apps/ai-service/docs/interviewer/footguns.md`, `docs/superpowers/specs/2026-10-07-interview-blueprint-design.md` (routing notes), `apps/web/CLAUDE.md` ("Deepgram+GPT+ElevenLabs" mentions)
- Test: `tests/evaluation/test_graders.py`

**Interfaces:**
- Consumes: Task 5's defaults.
- Produces: `UsageMeter.doc()` reports, per model, the prompt tokens, completion tokens and call count. `render.yaml` sets `LLM_SMART_MODEL=deepseek/deepseek-v4.1-flash-1017`, `LLM_FALLBACK_MODELS=anthropic/claude-haiku-5.5`, `EVALUATION_MODEL=deepseek/deepseek-v4.1-flash-1017`, `EVALUATION_MODEL_B=minimax/minimax-m3.1-flash`, `EVALUATION_TIEBREAK_MODEL=anthropic/claude-haiku-5.5`, and no longer lists `GEMINI_API_KEY`, `GROQ_API_KEY`, `LLM_API_KEY`, `LLM_MODEL_NAME`, `LLM_BASE_URL`.

- [ ] **Step 1: Write the failing tests** in `tests/evaluation/test_graders.py`:

```python
def test_default_graders_use_three_model_families():
    # build_eval_chats(default settings) -> models ("deepseek/deepseek-v4.1-flash-1017", "minimax/minimax-m3.1-flash", "anthropic/claude-haiku-5.5")

def test_usage_doc_is_split_by_model():
    # two calls on model x (10/5 and 20/7 tokens), one on model y -> doc()["by_model"]["x"] == {"calls": 2, "prompt_tokens": 30, "completion_tokens": 12}
```

- [ ] **Step 2: Run** `.venv/bin/python -m pytest tests/evaluation/test_graders.py -q`. Expected: the first passes after Task 5; the second fails unless `UsageMeter` already splits by model. If it already does under another key, keep that key and assert on it instead.
- [ ] **Step 3: Implement** the per-model split if missing, keeping every existing `usage` key. Update the comment at `graders.py:63-70` to name the current models.
- [ ] **Step 4: Rewrite the env examples and deploy files.** `.env.example`: delete the `LLM_*`, Gemini, Groq and Cloudflare sections; add an "LLM (OpenRouter)" section with `OPENROUTER_API_KEY`, `LLM_FAST_MODEL`, `LLM_SMART_MODEL`, `LLM_FALLBACK_MODELS`, `RESUME_MAX_OUTPUT_TOKENS`, `RESUME_DEADLINE_SECONDS` and the three `EVALUATION_*` models with the values in Global Constraints. `infra/`: replace the `LLM_BASE_URL`, `LLM_MODEL_NAME`, `RESUME_LLM_MODEL` lines with `OPENROUTER_API_KEY` passthrough. `render.yaml` as in Interfaces.
- [ ] **Step 5: Update the docs** to the model table in the spec. `app/llm/README.md` records: one transport, tiers, the backup model, the per-task caps and deadlines, and that no `reasoning` field is sent on the fast and smart tiers. Do not edit the root `CLAUDE.md`: draft its replacement OpenRouter paragraph in the task report for the owner.
- [ ] **Step 6: Run** `grep -rniE "groq|gemini|cloudflare|generativelanguage" apps/ai-service/app apps/ai-service/scripts apps/ai-service/.env.example render.yaml infra --include="*" -l` from the repo root. Expected: no file listed except `infra/.env` (the owner's local file, not edited).

### Task 7: Local env and paid verification (main session, not a subagent)

**Files:**
- Modify: `apps/ai-service/.env` through `pnpm exec dotenvx set NAME value --no-armor` only.

- [ ] **Step 1:** List the key names in `apps/ai-service/.env` and set `LLM_SMART_MODEL`, `LLM_FALLBACK_MODELS`, `EVALUATION_MODEL`, `EVALUATION_MODEL_B`, `EVALUATION_TIEBREAK_MODEL` to the Global Constraints values where the file overrides them.
- [ ] **Step 2:** With no prep run in flight, start the API and ai-service, run one real prep (about 1 cent) and read it in Intelligence → Interview prep. Expected: every stage completes on `deepseek/deepseek-v4.1-flash-1017`, no "no salvageable JSON", each reply's completion tokens below its cap.
- [ ] **Step 3:** Run one grading on an existing transcript (about 1-2 cents). Expected: graders A and B finish on their models and the run document's `usage` shows tokens per model.
- [ ] **Step 4:** Report the measured cost of both, then stop the servers.

## Owner steps after review

1. Commit and push `main`; Render rebuilds the ai-service.
2. In the Render dashboard delete `GEMINI_API_KEY`, `GROQ_API_KEY`, `LLM_API_KEY`, `LLM_MODEL_NAME`, `LLM_BASE_URL` and set the five model variables if the dashboard overrides `render.yaml`.
3. Review the drafted root `CLAUDE.md` paragraph.

## Calls made in this plan (the owner may overrule)

- `ResearchLLMClient` is deleted, not kept as a wrapper; the builders in `app/llm/client.py` are the one place a task's tier, cap and deadline are set.
- Blueprint rate-limit waits are capped at two (today's behaviour when a paid provider answers first); the long free-tier patience goes with the free tier.
- `blueprint_parallel` now always uses `BLUEPRINT_CONCURRENCY`; it was forced to 1 only to protect Groq's free per-minute budget.
- New env names `RESUME_MAX_OUTPUT_TOKENS` and `RESUME_DEADLINE_SECONDS` replace `RESUME_FALLBACK_*`.
- No `reasoning` field is added on the fast and smart tiers; Task 7 checks replies fit their caps.
