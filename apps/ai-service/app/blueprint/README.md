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

## Side Effects

- LLM calls (Gemini first when `GEMINI_API_KEY` is set, then the Groq free-tier chain), with schema validation and one repair round.
- Writes `blueprint_runs`, `interview_blueprints` and `answer_keys` in MongoDB; reads the problem bank.
- DSA reference solutions are executed in the sandbox from `app/questions/content/sandbox.py`.

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
