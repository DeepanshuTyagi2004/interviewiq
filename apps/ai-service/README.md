# interviewiq-ai-service

Python FastAPI service — the home for **all LLM orchestration and inference** across
InterviewIQ. The backend (interviewiq-api) holds no LLM calls; everything LLM-shaped
lives here.

Currently implements the **interview-intelligence pipeline**: scrape interview
experiences → extract structured signals with a local LLM → synthesize per
company+role+level briefs → serve them to the backend. It also holds the problem bank
(`app/questions/`) and builds interview blueprints (`app/blueprint/`). Profile synthesis is stubbed
(`app/profile_synthesis/`); the live interviewer that will run blueprints is the next phase.

## Layout

```
app/
  config.py            Settings — all from env, required vars fail fast (no defaults)
  main.py              FastAPI app + lifespan (connect Mongo, build LLM, start scheduler)
  cli.py               `python -m app.cli` — run the full pipeline once
  llm/                 LLM client abstraction (swap models by changing one class)
  models/              Pydantic contracts: RawExperience, ExtractedSignals, InterviewBrief
  db/                  Motor (async Mongo) connection + repositories + indexes
  prompts/             extraction + synthesis prompt templates (versioned)
  jobs/                extraction, synthesis, pipeline orchestration, scheduler
  api/                 FastAPI routes + admin (run/status, submit experience) + key dep
  questions/           problem bank: collectors, index, per-problem content
  blueprint/           interview blueprints: selection, answer keys, persona, playbooks, policies, runs + trace
  profile_synthesis/   STUB — future candidate profile synthesis
  research/, interviewer/, evaluation/, rounds/, gates/, linkedin/, resume/, profile_scoring/, exa/, obs/, templates/
                       (see Subdirectories below)
tests/                 self-checks (run: python -m tests.test_json_parse)
```

> **Ingestion:** the automated scraping collectors were removed (the collection
> approach is being redesigned). The current source is **first-party paste-in**:
> users submit their own interview experiences (`POST /admin/experiences`, proxied by
> interviewiq-api's `POST /api/v1/experiences`), which land as `pending` and are
> processed by the same extract → synthesize pipeline.

## Configuration (all from environment)

Required — the service **fails fast at startup** if any is unset (LLM calls also need `OPENROUTER_API_KEY`, the only LLM key):

| Var | Purpose |
|---|---|
| `EXA_API_KEY` | Exa search key. |
| `MONGODB_URL` | MongoDB connection string. |
| `INTERNAL_API_KEY` | Shared secret with interviewiq-api. |

LLM: OpenRouter is the only provider. Set `OPENROUTER_API_KEY`; models, caps and deadlines have defaults
(`LLM_FAST_MODEL`, `LLM_SMART_MODEL`, `LLM_FALLBACK_MODELS`, `EVALUATION_*`; see `app/llm/README.md`).
Old `LLM_API_KEY`, `LLM_MODEL_NAME`, `LLM_BASE_URL`, `GEMINI_*`, `GROQ_*` and `CLOUDFLARE_*` variables are ignored.

Optional (defaults in `app/config.py`): `MONGODB_DB`, `API_BASE_URL`,
`SCRAPER_DELAY_SECONDS`, `SCRAPE_INTERVAL_DAYS`, `BRIEF_MIN_INTERVAL_HOURS`,
`BRIEF_MIN_EXPERIENCES`, `BRIEF_LOOKBACK_MONTHS`, `SCHEDULER_ENABLED`.

## Run

Usually via `interviewiq-infra` (`docker compose up`). Standalone:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export OPENROUTER_API_KEY=<openrouter-key> EXA_API_KEY=<exa-key> \
       MONGODB_URL=mongodb://localhost:27017 INTERNAL_API_KEY=dev-key
uvicorn app.main:app --reload --port 8000
```

## Endpoints

- `GET /health` — public; reports MongoDB + LLM connectivity.
- `GET /briefs/{company}/{role}/{level}` — internal key; the pre-generated brief, or 404.
- `GET /experiences/{company}/{role}/{level}` — internal key; paginated raw experiences + signals.
- `POST /blueprints/runs` — internal key; start a session's blueprint run (one running run per
  session; a second start returns the live one). `GET /blueprints/runs/{id}` (compact status),
  `POST /blueprints/runs/{id}/cancel`, `GET /blueprints/sessions/{session_id}[?version=N]`.
- `/admin/blueprints/*` — internal key; diagnostics for the admin "Interview prep" tab: run list and
  full trace, bench runs, re-runs, versions, diffs, cached answer keys.
- `POST /linkedin/parse` — internal key; raw body of the candidate's LinkedIn "Save to PDF" file
  (`Content-Type: application/pdf`, up to 5 MB). Rejects PDFs that aren't LinkedIn's export
  (`422 linkedin_pdf_unrecognized`) or have no text layer (`422 linkedin_pdf_unreadable`), redacts
  emails and page footers, then applies the exact-quote evidence gate to one LLM extraction. The
  file and its text are never stored or logged. Nothing is fetched from LinkedIn.

Internal endpoints require the `X-Internal-Api-Key` header.

**Interview blueprints** live in `app/blueprint/` (spec:
`docs/superpowers/specs/2026-10-07-interview-blueprint-design.md`). A run goes context → selection
(deterministic, `selection.py`) → answer keys (cached per problem, DSA solutions sandbox-checked) →
persona → personalization → playbooks (one LLM call per slot) → policies (template) → assemble +
validate, recording every stage and LLM call in `blueprint_runs`. Prompts (`prompts.py`), the
policies template (`policies.py`), the topic dictionary (`topics.py`) and the selection weights are
product-IP drafts for human review. `app/obs/` is an **optional** Langfuse span helper (a no-op unless
`LANGFUSE_ENABLED` and keys are set).

## Swapping the LLM

Callers depend only on the abstract `LLMClient` (`app/llm/client.py`). Change a model with `LLM_FAST_MODEL`,
`LLM_SMART_MODEL` or `LLM_FALLBACK_MODELS`; all calls go to OpenRouter through `OpenRouterClient`.

## Caveats (honest)

- **Scraping was removed** — the automated collectors (Reddit / LeetCode Discuss /
  GeeksforGeeks / AmbitionBox) are gone while the collection approach is redesigned.
  Ingestion today is first-party paste-in. The `Source` enum keeps the old labels so a
  new collector can reuse them.
- Prompt templates in `app/prompts/` are **versioned drafts** pending human review (product IP).
  Bump `EXTRACTION_PROMPT_VERSION` / `BRIEF_PROMPT_VERSION` when you change them — the
  version is recorded on every processed document so old data can be re-processed.

## Company research pipeline

**What runs (`research-v5-overview`).** A research runner takes catalogue companies through
`resolve` -> `profile` -> `write_draft`. Searches and evidence-bound extraction produce company identity
and a sourced `profile.overview`; profile facts such as sector, headquarters or funding are retained
when present in the same evidence. There are no culture, pay, role/JD or interview searches in new runs.
Profile uses one general overview search and, when the company domain is known, one official about-page
search. At most one additional overview search runs if overview is missing (also bounded by
`RESEARCH_FOLLOWUP_MAX_QUERIES`); missing optional profile facts do not trigger extra searches.
`write_draft` persists **suggestions only** to `company_drafts`, with `scope: "overview"` and
`status: "pending_review"`. It never writes the API's manual enrichment store. Humans enrich and
submit culture, compensation, role/JD and structured interview content through the admin API.
Every run, company, node, Exa call and
LLM call is traced into the research trace collections (events + payloads, expiring after
`RESEARCH_TRACE_TTL_DAYS`), which the web app's Intelligence page (Companies / Runs tabs) reads. A weekly cron
(`RESEARCH_CRON`, only when `SCHEDULER_ENABLED=true`) starts a run for stale companies. All settings are
documented in `.env.example` (`RESEARCH_*`).

**Coverage and evidence.** New suggestion coverage tracks overview plus six existing profile facts;
intentionally omitted culture and roles never count as missing. Source quotations are validated against
returned text; unsupported data stays unavailable. Budget, cache, provider/model routing and record/replay
behavior are retained. `company_profile.py` is now **`v3-overview-draft`, requiring human review before
production use**. Offline tests do not imply live-provider evaluation or prompt approval.

**Upgrade / saved runs.** New runs pin both `pipeline_version` and `node_order`. Startup checks all
unfinished runs, including paused runs, before opening providers. Legacy, unversioned or incompatible
checkpoints are explicitly failed with `PipelineVersionMismatch` and an instruction to start a new
overview run. Manual resume performs the same check. Saved item state, node progress, completed items,
trace history and historical drafts remain available; a legacy `compensation` or `roles` checkpoint is
never resumed into the new graph. Current-version pauses still resume after their last completed node.

**History.** Existing full research snapshots remain readable with their original sections and coverage.
New drafts get the next version; earlier pending drafts may be marked superseded, but their contents
are retained. The new overview diff excludes culture/role sections, so their intentional omission does
not appear as a deletion suggestion against an old approved full snapshot. Legacy normalization and
grounding code/tests remain for historical data; those nodes are no longer in the running graph.

**Automatic jobs.** The old `brief-generation` interval job and startup missing-brief backfill are
disabled. `BRIEF_REFRESH_INTERVAL_DAYS` no longer schedules detailed company/role research. The
existing explicit admin brief-generation endpoint remains available; interview prep, question-bank
collection and live interview flows are independent. Only the overview runner is scheduled here.

**Modes** (`RESEARCH_MODE`, or per run):
- `live`: real Exa and LLM calls.
- `record`: live, and every response is saved to `RESEARCH_FIXTURES_DIR` (gitignored; the files are real web text).
- `replay`: serves the saved responses, so a run is free, deterministic and offline.

**Research LLM routing.** Research calls run on OpenRouter's fast tier (`LLM_FAST_MODEL`), with OpenRouter trying
`LLM_FALLBACK_MODELS` when the model errors. The same client serves question-bank content, profile scoring and interview
blueprints on the smart tier, each with its own deadline and output cap. Invalid or truncated output gets at most one
format repair.

| Setting | Default | Scope |
|---|---|---|
| `RESEARCH_LLM_DEADLINE_SECONDS` | 75s | One LLM call, including its backup model |
| `RESEARCH_OPERATION_TIMEOUT_SECONDS` | 90s | Source chunks/repairs and gateway queue-inclusive calls |
| `RESEARCH_MAX_OUTPUT_TOKENS` | 2048 | Research output cap |
| `RESEARCH_CHUNK_CHARS` / `RESEARCH_MAX_CHUNKS` | 4500 / 4 | Overlapping source windows; oversized input fails explicitly |

Source windows preserve absolute evidence offsets. Partial window failures remain visible and get
the existing bounded saved-source retry; they are not treated as complete extraction. These caps are
per extraction operation, **not a deadline for the entire company run**. No production latency gain
is claimed from mocked timeout tests. Changed extraction prompts need new fixtures when using replay.

LLM spans and newly recorded fixtures retain the model that actually answered, including backup-model
responses. Cache entries are separated by the non-secret routing identity (the tier model and the backup
model list), so changing either misses the cache once; hits keep the original response's attribution.
Routing identities omit URL credentials, query strings and fragments.

**CLI** (examples from `app/research/cli.py`):

```bash
# ad-hoc company, nothing else running: no API, no Mongo, free replay
python -m app.research.cli run --name "Meesho" --mode replay --memory --verbose

# record real responses once (costs Exa + LLM calls), then replay them for free
python -m app.research.cli run --name "Meesho" --mode record --memory

# catalogue companies by slug (needs interviewiq-api running); writes to MONGODB_DB
python -m app.research.cli run --company meesho --company razorpay --mode live
```

Exit code: 0 all companies done/skipped, 1 any failed, 2 bad arguments / nothing to run.

**Mongo contract tests.** The store contract tests run against the in-memory store always, and against a real
MongoDB when given a URL:

```bash
RESEARCH_TEST_MONGO_URL=… .venv/bin/python -m pytest tests/research/test_store_contract.py
```

**Local walkthrough** (host processes, no Docker). This uses the dev databases and spends a few Exa and LLM calls
in record mode: about 2 each per company in Phase 1.

1. In `apps/ai-service/.env`, set:
   - `SCHEDULER_ENABLED=false`
   - `MONGODB_DB=interviewiq_intelligence_dev`
   - `RESEARCH_MAX_EXA_CALLS=60`
   - `RESEARCH_MAX_LLM_CALLS=250`
2. Start the stack with `pnpm dev`. Check the API's startup log shows migration `0002_company_research` applied, and the ai-service log shows the research runner started.
3. Sign in as an admin and open `/intelligence?tab=companies`. Add **Meesho** (website `meesho.com`), **Razorpay** and **TCS**. Each row shows "Never researched".
4. Open the **Runs** tab. Choose mode `record`, then **Start selected…** with all three. Watch for:
   - the trace tree filling up (run → company → resolve → exa / llm → write_draft);
   - the minimap pulsing the active node;
   - console lines streaming;
   - the budget meters counting up.
5. Click an `llm` step and check the Prompt, Reply, Input, Output, Logs and Raw tabs. Click **Copy for Claude** and paste it somewhere. It should start with the context header and contain the fenced blocks.
6. Start another `record` run of all three. Press **Pause** while the first company is in `resolve`. That company finishes its current node and parks; the others stay queued; the run reads `paused`. Press **Resume**: in the trace, `resolve` does **not** run again for the parked company. Then start a run and press **Stop**: the companies end `cancelled`, and no draft appears in `company_drafts` for that run.
7. **Restart check.** Pause a run, restart the ai-service, then open the run. It is still `paused`, and Resume finishes it.
8. **Replay check.** Start a `replay` run of all three. It completes with the Exa and LLM meters at 0. The companies end `skipped`, since nothing changed since their drafts.
9. **Budget check.** Start a `live` run with the LLM cap set to 1 (Set caps right after starting). The run auto-pauses with "budget cap reached". Raise the cap and Resume, and it completes.
10. On the Companies tab, every researched company reads "Awaiting review". Archive TCS, then start an "all" run: TCS is not included.
11. As a non-admin student, `/jobs` lists only the published companies. Admin-added companies stay hidden until Phase 2 approval.

## Live interviewer worker (Module 03)

A LiveKit Agents worker that runs a prepared blueprint by voice (spec:
`docs/superpowers/specs/2026-10-08-live-interviewer-design.md`). It is a separate process:

    pnpm --filter @interviewiq/ai-service dev:interviewer      # = .venv/bin/python -m app.interviewer.worker dev

Needs `LIVEKIT_*`, `DEEPGRAM_API_KEY`, `OPENROUTER_API_KEY`, `MONGODB_URL`, `API_BASE_URL` and `INTERNAL_API_KEY` in
`.env`. The API dispatches it (agent name `interviewer`) when a candidate goes live.

Hosting (the dev deploy): the worker runs on LiveKit Cloud (`lk agent create` from a clean copy of `app/`, `requirements.txt`, `Dockerfile` and
`start.sh`, without this folder's `package.json`, which makes the CLI treat it as a Node project; secrets from a file, minus `LIVEKIT_*`, which
LiveKit injects). The Dockerfile's `CMD` is the worker (`python -m app.interviewer.worker start`, a fixed command is required); Render overrides it
with `dockerCommand: ./start.sh`, which runs only uvicorn unless `INTERVIEWER_IN_CONTAINER=true` also starts the worker beside it.
Deploy it with `pnpm deploy:worker` (`apps/ai-service/scripts/deploy-worker.sh`, which stages that clean copy; `livekit.toml` holds the agent id).
Liveness: once the worker registers with LiveKit it upserts a heartbeat document (`worker_heartbeats`, `_id` = agent name) every 15 s
(`app/interviewer/heartbeat.py`), and `GET /health` reports `"interviewer": "ready"` while it is under 45 s old, else `"down"`. LiveKit's free plan
scales an idle worker to zero; the only thing that starts it again is a dispatch, which the API sends from its readiness check for a round that
could go live. `INTERVIEWER_IDLE_PROCESSES` and `INTERVIEWER_LOAD_THRESHOLD` shrink the worker for small hosts.

- Text-only rehearsal, no LiveKit: `.venv/bin/python -m app.interviewer.simulate --session <id> --script <file>`
- Replay a session's decisions: `.venv/bin/python -m app.interviewer.trace <session_id>`
- Latency spike: `.venv/bin/python scripts/interviewer_latency_spike.py --session <id>`

---

## EGM Contract

### Overview
The service root. `app/` is the FastAPI package (see [app/README.md](./app/README.md)); `scripts/` holds developer tools (see [scripts/README.md](./scripts/README.md)); `docs/` holds `evaluation.md`, `question-bank.md`, `round-packs.md` and design specs. Deploy files: `Dockerfile` (default `CMD` is the voice worker, `python -m app.interviewer.worker start`), `start.sh` (container entrypoint: uvicorn on `$PORT`, plus the worker when `INTERVIEWER_IN_CONTAINER=true`; exits when either exits), `livekit.toml` (LiveKit Cloud agent id), `requirements.txt`.

### Interface
- HTTP service: `uvicorn app.main:app` (dev: `pnpm --filter @interviewiq/ai-service dev`, port 8000). Routes are listed in [app/api](./app/api/README.md), [research](./app/research/README.md), [blueprint](./app/blueprint/README.md), [evaluation](./app/evaluation/README.md) and [linkedin](./app/linkedin/README.md).
- Voice worker: `pnpm --filter @interviewiq/ai-service dev:interviewer`.
- Management commands: `python -m app.cli`, `python -m app.questions_cli`, `python -m app.research.cli`.
- `package.json` scripts: `setup`, `dev`, `test`, `dev:interviewer`.

### Invariants
- Required settings: `EXA_API_KEY`, `MONGODB_URL`, `INTERNAL_API_KEY`; startup fails fast without them. LLM calls need `OPENROUTER_API_KEY`.
- Internal routes require the `X-Internal-Api-Key` header.
- Python deps live in `requirements.txt`; `package.json` only lets turbo and pnpm run tasks.

### Side Effects
- Connects to MongoDB, calls Exa and the LLM providers, and (worker) connects to LiveKit; see [app/README.md](./app/README.md) for the full list.

### Verification
- Run: `pnpm --filter @interviewiq/ai-service test` (runs `.venv/bin/python -m pytest -q`; set up the virtualenv with `pnpm --filter @interviewiq/ai-service setup`).

### Subdirectories
- [app](./app/README.md) - the service package and its subpackage index.
- [scripts](./scripts/README.md) - rehearsal, judge, gate-eval and deploy scripts.
