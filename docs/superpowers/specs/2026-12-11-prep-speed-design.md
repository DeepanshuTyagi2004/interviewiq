# Faster interview prep (blueprint runs) — design

Date: 2026-12-11. Status: draft for owner approval.

## Why

Booking a round starts prep: the AI service builds the interview blueprint before the candidate can see the brief. On
the deployed dev stack, prep of session `6234f0b6` (run `bpr_93252d6d3b7248c889a8`, DSA, 40 min) took 404 s plus about
25 s for the sleeping AI service to wake. Candidates who book "start now" wait on this screen. The goal is a brief in
seconds for most bookings, without lowering blueprint quality.

Where the time went in that run (stored trace, `blueprint_runs`):

| Stage | Time | Note |
|---|---|---|
| answer_keys | 340 s | 4 keys written in parallel (12-39 s each), 3 reviews (41-54 s), one review (`expression-add-operators`) looped on "HTTP 200 but malformed body" until the 300 s call deadline, then was skipped |
| persona | 11 s | sequential after answer_keys |
| personalization | 22 s | sequential |
| playbooks | 28 s | 4 calls in parallel; 163 s and 204 s in the two runs before this one |
| everything else | about 2 s | |

For comparison, October runs on `openai/gpt-oss-120b` (fast providers) took 10-20 s in total, 2-7 s per stage. Every
call now goes to `deepseek/deepseek-v4.1-flash-1017` (OpenRouter-only since 2026-12-11), which takes 10-55 s per call.
The blueprint client sends no `reasoning` field, so the model reasons at its default.

## Goals

1. A typical prep for a problem set already seen finishes in well under a minute on DeepSeek; target 20-30 s with
   lower reasoning.
2. No single model call can stall a prep for minutes.
3. The AI service is awake whenever the API is.
4. Malformed model replies are diagnosable from the logs, and their cause is fixed.

## Non-goals

- Changing the prep model or provider. The owner chose: lower DeepSeek reasoning first; if quality or speed is not
  good enough, keep DeepSeek at its default reasoning (today's behaviour). A different prep model is out of scope.
- Paid hosting, or keeping both Render services awake around the clock (the free tier's 750 instance-hours a month
  cover one service, not two).
- Changing what a blueprint contains, how problems are selected, or the candidate-facing prep screens.

## Anti-goals (a failure even if it is faster)

- A blueprint built on an answer key the sandbox did not verify.
- Lower blueprint quality as judged by `scripts/judge_blueprints.py`.
- An unreviewed key served from the cache as if reviewed.
- A prep that fails where it used to succeed.

## Approaches considered (for keeping the review off the critical path)

- **A. Inline review, fail fast (chosen by the owner).** The review keeps running during the prep, but with its own
  short deadline and no retry loop on a bad reply. If it fails, the run uses the sandbox-verified key unreviewed, and
  the key is queued for a background review that caches it. Same quality as today when the review works; with
  pre-built keys a booking-time review only happens for a problem never prepped before.
- B. Never review during booking: always use the unreviewed key and review later. Always fastest, but a first-time
  problem's brief can carry an uncorrected claim (a wrong complexity, for example) into its playbook and grading.
- C. Drop the review. Rejected: it catches real errors (an O(n) algorithm called O(n^2)).

## Design

### 1. Pre-built answer keys

A script, `apps/ai-service/scripts/prebuild_answer_keys.py`, builds and caches answer keys ahead of time through the
existing `key_for` path, so cache rules, key ids (`{round_type}:{slug}:{content_hash}:{key_version}`) and the sandbox
check stay exactly as they are.

- Scope: every DSA and online-assessment problem in `interview_questions` that prep can select (the same eligibility
  as selection: verified content with two runnable examples; about 1,080 per `docs/question-bank.md`), and the
  non-DSA extras keys (design, LLD, behavioural, hiring-manager) for each level band. It skips problems that already
  have a cached key at the current `key_version`.
- Run it in batches with bounded concurrency (reuse `BLUEPRINT_CONCURRENCY`) and print progress, cost from OpenRouter
  `usage.cost`, and failures. Flags: `--dry-run` (count only), `--limit N`, `--round-type`, `--slug`.
- It is resumable: re-running continues where it stopped, because cached keys are skipped.
- Before the full run, run `--limit 20` and report the measured cost per key; the owner approves the full run.
  Estimate for the DSA keys: about $3-6 in total.
- A key that fails the sandbox stays uncached, as today, and is listed in the script's output.
- Re-run the script whenever `KEY_VERSION`/`EXTRAS_KEY_VERSION` changes or the bank is re-ingested. Document this in
  `apps/ai-service/docs/question-bank.md` and the blueprint README.

### 2. Fail-fast review and background review

- The review call (`answer_keys._review`) gets its own deadline, `BLUEPRINT_REVIEW_DEADLINE_SECONDS` (default 60),
  instead of the shared 300 s `BLUEPRINT_DEADLINE_SECONDS`.
- A malformed or unparseable review reply is not retried inside the prep (no transient retries, no key cool-down loop
  for this call). One attempt, then the key goes on unreviewed. Generation and repair calls for keys keep today's
  retries: a missing key fails the prep, a missing review does not.
- When the review fails or times out, the run continues with the sandbox-verified key (as today) and stores it as
  pending review: saved in `answer_keys` with `reviewed: false`. A cache read admits only reviewed keys (review
  source `llm` or `gate`), so a pending key is never served as a cache hit. Existing cached documents are reviewed by
  construction (unreviewed keys were never stored) and stay valid.
- A background job in the AI service's existing APScheduler (`app/jobs/scheduler.py`) reviews pending keys: every 30
  min, at most 10 keys per tick, one at a time, with the 60 s deadline. A key whose review succeeds is updated to
  reviewed and becomes a cache hit. A key that fails 3 times stays pending and is logged for a human. The pre-build
  script also reviews pending keys.
- The free-tier service sleeps, so the job runs only while it is awake; pending keys persist in Mongo and are picked
  up on the next awake tick.

### 3. Overlapping stages

In `app/blueprint/pipeline.py`, run persona and personalization concurrently with the answer_keys stage, since neither
reads the keys (persona takes the context, arc, shape, realism traits and seed; personalization takes the context and
the planned problem titles). Playbooks still
wait for all three. Keep the trace stages and their order in the trace document unchanged; each stage records its own
start and end, so stages may overlap in time.

- If answer_keys swaps a problem for a fallback (`next_fallback`), personalization must reflect the final problem set.
  The builder checks whether personalization's output names problems; if it does, either run personalization after
  the final set is known (only persona overlaps) or re-run it for the swapped titles. Pick whichever keeps the output
  identical to a sequential run.
- Check the realism draw between personalization and playbooks for any dependency on keys before moving it.
- A failure in any of the three concurrent stages fails the run exactly as today (sibling cancel, as `run_all` does).

### 4. AI service awake while the API is

The API pings the AI service's `/health` every 10 min from its existing in-process scheduler (`apps/api/src/index.ts`,
alongside the blueprint reconcile job), using `aiService.health()`. Interval: `AI_SERVICE_KEEPALIVE_MS` (default
600000; 0 disables). This keeps the AI service up whenever the API is awake, and adds no hours beyond the API's own
awake time. The API itself still sleeps after 15 idle minutes, and then both sleep. Local dev: harmless (the call
fails quietly when the AI service is down).

### 5. Diagnose and fix malformed replies

- In `app/llm/client.py`, when a 200 reply is malformed or has no salvageable JSON, log at warning level:
  `finish_reason`, `native_finish_reason` if present, `usage` (prompt, completion and reasoning tokens), whether
  `content` was null or empty, whether `reasoning` text was present and its length, and the first 300 characters of
  content. Never log the API key or the prompt.
- Reproduce: a dev script sends the stored review prompt for `expression-add-operators` (from its blueprint trace or
  rebuilt with `P.dsa_key_review`) 5 times at default reasoning and records the fields above. Cost: a few cents.
- Fix per cause. Expected cause: the model spends the 12,000-token output cap on reasoning and returns empty content
  with `finish_reason: length`. If so, the reasoning setting below fixes it; also treat empty content with
  `finish_reason: length` as its own error ("output cap reached") that is not retried with the same payload. If the
  cause is something else, the fix goes in the plan as a follow-up task with the evidence.

### 6. Lower reasoning for prep (owner decision: try first, test, else revert)

- New setting `BLUEPRINT_REASONING` (`none|minimal|low|medium|high`; empty = send no `reasoning` field, today's
  behaviour, see call 3). The blueprint client (`build_blueprint_llm`) passes it to OpenRouter as the `reasoning`
  field. It covers every blueprint call: keys, review, persona, personalization, playbooks.
- Default stays empty (no change) until the test passes.
- Test: run the blueprint bench (`apps/api/scripts/dev/bench-blueprints.ts`) on the same persona × JD × round sample
  twice, once with no reasoning field (baseline) and once with `BLUEPRINT_REASONING=low`; then judge both with
  `scripts/judge_blueprints.py`. Compare per-run time, per-stage time, failure rate and every judge dimension.
- Pass: median prep time drops by at least a third, no new failures, and no judge dimension drops by more than 0.3
  points on average. If `low` passes, also try `minimal` and keep the fastest setting that passes.
- If neither passes, keep the default (no reasoning field) and record the result. Items 1-5 ship either way.
- The owner sees the comparison table before the default changes.

## Expected result

| Case | Today (DeepSeek) | After 1-5 | After 1-6 (if reasoning passes) |
|---|---|---|---|
| All problems pre-built, AI service awake | about 60-250 s | about 40-60 s (playbooks dominate) | about 20-30 s |
| A problem never seen before | up to 7 min | about 1.5-2 min | about 40-60 s |

## Constraints

- OpenRouter is the only LLM provider; every call goes through `app/llm/`.
- Do not edit ai-service `.py` files while prep runs are in flight on a shared database (local and deployed share
  Supabase and Atlas).
- Tests: do not run suites unless the owner asks; the plan lists which tests change.
- Work stays uncommitted for the owner to commit.

## Calls made after the builder check (author's calls, autonomous run 2026-12-11)

1. **Review deadline and no-retry.** The review uses its own client built by `build_task_llm_client` with
   `deadline_seconds=BLUEPRINT_REVIEW_DEADLINE_SECONDS`. The shared OpenRouter client gets an optional constructor
   flag (`retry_bad_reply`, default True, so every other task is unchanged); the review client sets it False, so a
   malformed or unparseable 200 raises at once instead of cooling and rotating. `_review` calls `structured()` with
   zero transient retries and no repair round. Changing `app/llm/client.py` this way is in scope.
2. **Pending keys share the key's `key_id` document** with `review_state: "pending"` and `review_attempts`. A cache
   read that finds a pending key does not regenerate it (it is sandbox-verified): it runs the fail-fast inline review;
   success marks it reviewed. So a later run never overwrites a pending key with a fresh generation. When the review
   fails, playbooks and grading use the unreviewed key, as today. The admin key view shows the review state.
3. **`BLUEPRINT_REASONING` empty means no `reasoning` field** (today's behaviour). This is a special case, not
   `reasoning_param("")`, which disables reasoning. The shared OpenRouter client gets an optional `reasoning`
   constructor argument (default None, no field sent); `build_blueprint_llm` passes it.
4. **Persona and personalization both overlap the answer_keys stage.** Personalization runs on the planned titles;
   if answer_keys swapped a problem for a fallback, personalization re-runs on the final titles before playbooks
   (rare). The persona stage's realism reads do not depend on keys. The failure path must name the stage that
   actually failed: replace the single `trace.current` assumption with per-stage failure recording.
5. **Background review job** registers in `app/jobs/scheduler.py` regardless of the research job (the deployed
   service logs `scheduler=True`, so the scheduler runs there). Spend is bounded by 10 reviews per 30 min tick (about
   $0.02 per tick at most); no extra approval needed.
6. **Pre-build scope and budget gate.** Eligibility reuses the selection stage's own filter (builder finds and imports
   it; no copy). Without `--all` the script stops after `--limit` (default 20) and prints cost per key; the full run
   needs `--all`. The full run happens after the reasoning decision (item 6), with the chosen setting, so cached keys
   match what prep will use. In this autonomous run, the full run goes ahead only if the measured cost is at most
   $0.01 per key.
7. **Keepalive** runs in every environment; a failed ping is already silent.

## Left to the builder

- Exact module layout of the pre-build script and the background job.
- How the "pending review" flag and retry count are stored on the key document, provided cache reads admit only
  reviewed keys.
- Log wording and field names in item 5.
- The bench sample size for item 6 (enough runs to compare medians: at least 12 per arm).

## Findings

### Malformed review reply (Task 7)

Script: `apps/ai-service/scripts/repro_key_review.py`. Key: stored `expression-add-operators` (review_state absent). Model `deepseek/deepseek-v4.1-flash-1017`, `max_tokens` 12000, 5 parallel calls per setting, 2026-12-11. Raw replies, so no client retry.

| `--reasoning` | sent | finish_reason | content | latency | reasoning tokens | parse |
|---|---|---|---|---|---|---|
| "" (default) | nothing | 3 of 5 `length`, 2 `stop` | 3 null, 2 ok | 34-43 s | 12000 on the 3 failures; 8293, 11398 on the 2 ok | 2 of 5 |
| `low` | `{"effort":"low"}` | 5 of 5 `length` | 5 null | 29-61 s | 12000 on all 5 | 0 of 5 |
| `none` | `{"enabled":false}` | 5 of 5 `stop` | 5 ok | 4.4-6.6 s | 0 | 5 of 5 |

Cause confirmed for this key at the default: the model spends the whole 12000-token cap on reasoning, so content is null with `finish_reason: length` (the old "HTTP 200 but malformed body"). Even the successful default calls used 8-11k reasoning tokens.

Unexpected: `effort: low` does NOT help on this model (worse in this sample, 0 of 5). `reasoning: {"enabled": false}` (BLUEPRINT_REASONING=none) fixes it fully: about 5 s, about $0.0008 per call, 5 of 5 parsed (schema validity not checked). Section 6's "try low first, then minimal" should start with `none`. The valid-content quality of the review at `none` is not yet judged (the bench and judge step in section 6 still applies).
Spend: about $0.07 total (default $0.029, low $0.035, none $0.004).

### Prep reasoning (Task 8)

Bench: `--only=C- --minutes=45 --concurrency=3` (13 cases, all five round types, three levels), local stack, AI service without `--reload`, 2026-12-11. Judge: `deepseek/deepseek-v4.1-flash-1017` on all three arms (`--since/--until` window per arm, 13 runs each). Personas are drawn per run, so arms are not the same candidates. The setting was confirmed by effect (stage times and run time, below), not from a trace field: runs do not store the reasoning parameter.

| Arm | `BLUEPRINT_REASONING` | completed | median run | p90 | min-max |
|---|---|---|---|---|---|
| baseline | empty (field not sent) | 13 of 13 | 141.2 s | 152.4 s | 77-160 s |
| none | `none` (`{"enabled": false}`) | 13 of 13 | 29.6 s (-79 %) | 36.6 s | 21-42 s |
| minimal | `minimal` | 13 of 13 | 93.5 s (-34 %) | 139.1 s | 52-143 s |

Stage medians (s): answer_keys 26.3 / 8.7 / 15.2, persona 13.6 / 5.3 / 8.4, personalization 24.3 / 6.6 / 20.8, playbooks 86.0 / 18.1 / 62.3 (baseline / none / minimal). Failures: none in any arm (13 of 13 completed). The structural audit flags the same 3 behavioural cases ("6 slots, expected 7 for behavioural") in every arm, so nothing new.

| Judge dimension (mean of 13) | baseline | none | none vs base | minimal | minimal vs base |
|---|---|---|---|---|---|
| overall | 2.62 | 2.31 | -0.31 | 2.31 | -0.31 |
| realism | 2.77 | 2.62 | -0.15 | 2.85 | +0.08 |
| level_fit | 3.08 | 2.92 | -0.15 | 3.15 | +0.08 |
| company_fit | 3.54 | 3.00 | -0.54 | 3.85 | +0.31 |
| candidate_grounding | 2.00 | 1.85 | -0.15 | 1.85 | -0.15 |
| branch_logic | 3.31 | 3.00 | -0.31 | 3.23 | -0.08 |
| hints | 3.62 | 3.31 | -0.31 | 3.77 | +0.15 |
| answer_key | 3.46 | 3.31 | -0.15 | 2.85 | -0.62 |
| spoken_naturalness | 3.38 | 3.23 | -0.15 | 3.54 | +0.15 |
| flow_and_timing | 2.00 | 2.00 | +0.00 | 2.15 | +0.15 |
| persona_fits_shape | 3.62 | 3.38 | -0.23 | 4.00 | +0.38 |
| round_fit | 3.00 | 2.38 | -0.62 | 2.77 | -0.23 |

Judge defect counts: baseline 161, none 173, minimal 152. Overall by round type (baseline / none / minimal): dsa 3.0 / 2.5 / 2.5, lld 2.33 / 2.33 / 2.67, system-design 3.0 / 2.5 / 2.5, behavioural 2.67 / 2.33 / 2.0, hiring-manager 2.33 / 2.0 / 2.0.

Verdict against the pass rule (time -1/3, no new failures, no dimension mean down by more than 0.3):
- `none`: time passes (-79 %), failures pass, judge FAILS: company_fit -0.54, round_fit -0.62, overall -0.31, branch_logic and hints -0.31. Default NOT changed.
- `minimal`: time passes only just (-34 %, p90 nearly unchanged), judge FAILS: answer_key -0.62, overall -0.31. Not adopted.
- Caveat: `overall` is an integer 2 or 3 per run (sd about 0.47) and n is 13 with different personas per arm, so a 0.3 move is about one run in four changing. `minimal` moves some dimensions up and some down by similar amounts, which looks like noise as much as a real effect. A re-run of the baseline arm would show the noise floor.
- Decision: `blueprint_reasoning` default stays "" (Task 7 showed review replies need `none`; a review-only setting is for the controller to rule on).

### Pre-build run (Task 9)

Run 2026-12-11 with code defaults (BLUEPRINT_REASONING empty, review reasoning none), `--concurrency 8`, through the production `key_for` path into the shared Mongo `answer_keys`.

- Dry run, targets / missing: dsa 535 / 438, system-design 111 / 97, lld 198 / 153, behavioural 645 / 558, hiring-manager 144 / 94 (total 1633 targets, 1340 missing). The dry run took 3m21s (sequential Atlas lookups).
- `--limit 20`: built 20, failed 0, $0.0311 (about $0.0016 per key), 5,435 tokens per key, 95 s. Gate passed (limit $0.01 per key; projected $2.1 against $15).
- `--all`: built 1225, pending review 16, already stored 274, failed 4. Cost $2.3354 ($0.0019 per stored key), 2,336,866 prompt + 4,815,443 completion tokens, wall time 75 min (4507 s).
- Failures (4, all DSA): longest-happy-string, lexicographically-smallest-string-after-applying-operations, guess-the-majority-in-a-hidden-array, least-operators-to-express-number. Reason for all: `llm_unavailable`, OpenRouter deadline exceeded after 300 s (retries hit the output cap). Across the run there were 80 failed provider attempts that were retried: 59 output cap reached before any content (reasoning used the 12000-token cap), 10 malformed body, 8 transport ReadError, 3 no salvageable JSON.
- `--review-pending`: reviewed 18, failed 8, gave up 1 (286 s). Some pending keys remain unreviewed; re-run `--review-pending` and re-run `--all` to retry the 4 failed keys.
- Total spend about $2.37 plus review cost (not reported by the script).
