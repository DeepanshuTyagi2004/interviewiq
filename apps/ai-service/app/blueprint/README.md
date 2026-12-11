# blueprint

## Overview

The interview prep phase (spec `docs/superpowers/specs/2026-10-07-interview-blueprint-design.md`). A booked round gets a blueprint built in eight stages: context, problem selection (deterministic, no LLM), answer keys (cached per problem), persona and arc, personalization, playbooks (one LLM call per slot), policies (template), then assemble and validate. Every stage and LLM call is recorded in `blueprint_runs`. Prompts, policies, topic dictionary and speech vocabulary are PRODUCT IP drafts for owner review.

## Interface

- `api.py`: `POST /blueprints/runs`, `GET /blueprints/runs/{run_id}`, `POST /blueprints/runs/{run_id}/cancel`, `GET /blueprints/sessions/{session_id}`; admin (`/admin/blueprints`): `GET /runs`, `GET /runs/{run_id}`, `POST /bench`, `POST /runs/{run_id}/rerun`, `GET /sessions/{session_id}/versions`, `GET /sessions/{session_id}/diff`, `GET /answer-keys/{round_type}/{slug}`.
- `pipeline.py`: `start_run()`, `cancel_run()`, `fingerprint()`, `PREP_VERSION`, `pick_shape()`, `pick_realism()`.
- Stages: `context.py` (`build_context`, `coding_fit()`, `MOCK_ROUND_MINUTES`), `selection.py`, `answer_keys.py` (`build_answer_keys()`, `key_for()`), `stages.py` (`persona_stage`, `personalization_stage`, `playbook_stage`, `plan_arc()`), `policies.py` (`policies()`, `POLICY_VERSION`), `assemble.py` (`invariants()`, `briefing()`).
- Data and vocabulary: `models.py` (`BlueprintRunRequest`, `DsaAnswerKey`, ...), `vocabulary.py` (`ACTIONS`, `PHASES`, `ALL_CONDITIONS`), `realism.py`, `shapes.py` (`choose_shape()`), `speech_vocab.py`, `topics.py`, `fundamentals.py`, `prompts.py`.
- Support: `llm.py` (`structured()`, `build_blueprint_llm()`), `store.py`, `trace.py` (`RunTrace`), `diff.py`.

## Invariants

- Problem selection is deterministic and explainable: every candidate a slot considered is kept with its score breakdown; a problem the candidate already got is never chosen again.
- `assemble.invariants()` must pass before anything is stored.
- The candidate sees only progress steps and a briefing, never topics, problems or difficulty.
- A mock round is 30, 35, 40 or 45 minutes (`MOCK_ROUND_MINUTES` = 45 is the maximum); the coding problem floor and minutes arithmetic live in `context.py` and `stages.py`.
- Branch conditions and actions come from fixed vocabularies in `vocabulary.py`.
- One running run per session (`RunAlreadyActive`); runs interrupted by a restart are marked failed at startup.
- Realism, shape and persona traits are drawn by code at prep and stored, so a re-prep keeps them.
- Persona and personalization run beside the answer keys (`BLUEPRINT_OVERLAP_STAGES`, default true; false restores the sequential order). The persona's inputs are drawn before the keys start, exactly as in the sequential run. A key-failure swap re-runs personalization on the final titles, and persona only if its time plan changed (it never does today: the plan reads slot kinds, not picks). Stages overlap in the trace, and a failure is recorded against the stage that raised (`StageError.stage`, `RunTrace.failing_stage()`), siblings cancelled.
- Answer keys are pre-built for every problem prep can select (`scripts/prebuild_answer_keys.py`, 2026-12-11: 1,245 built, 4 DSA failed, about $2.37). Re-run it after a `KEY_VERSION` or `EXTRAS_KEY_VERSION` change or a bank re-ingest, so prep finds every key cached.
- The key review uses its own client (`build_review_llm`): 60 s deadline (`BLUEPRINT_REVIEW_DEADLINE_SECONDS`), no repair and no quota waits, and a bad (malformed or empty) reply or a timeout fails at once; a 429 or transport error may still be retried by the client inside the 60 s deadline. Reasoning is off (`BLUEPRINT_REVIEW_REASONING`, default `none`: at default reasoning DeepSeek spent the whole 12,000-token cap thinking and returned empty replies). A failed review leaves the key pending (stored, `review_state` "pending", never marked reviewed). A pending key is still used unreviewed by the prep that made it and by later preps until its review succeeds (a prep that hits a stored pending key retries its review first). The scheduler's `key-review-sweep` reviews pending keys every 30 min, 10 per tick (`KEY_REVIEW_SWEEP_MINUTES`, `KEY_REVIEW_SWEEP_BATCH`), and gives up after 3 attempts (`review_failed`); `scripts/prebuild_answer_keys.py --review-pending` makes one pass with one attempt per key, and `--retry-failed` first puts `review_failed` keys back to pending.
- Prep reasoning (`BLUEPRINT_REASONING`) stays at the default (no `reasoning` field). In a 13-case bench `none` cut the median prep from 141 s to 30 s but company_fit and round_fit fell by more than the 0.3 bar, so the default is unchanged; owner decision pending (spec "Prep reasoning (Task 8)").

## Side Effects

- LLM calls (OpenRouter, smart tier), with schema validation and one repair round.
- Writes `blueprint_runs`, `interview_blueprints` and `answer_keys` in MongoDB; reads the problem bank.
- DSA reference solutions are executed in the sandbox from `app/questions/content/sandbox.py`.

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
