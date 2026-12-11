# scripts

## Overview

Developer and operations scripts for the ai-service. None is imported by the service at runtime. Run them from `apps/ai-service` inside its virtualenv.

## Interface

- `rehearse_flow.py`: the live interviewer's acceptance tools (subcommands `run`, `persona`, `personas`, `batch`, `judge`, `compare`, `variety`, `check`): rehearses a scripted or model-played candidate, scores records, checks for known problems. Scenario files are in `flow_scenarios/`.
- `interviewer_text_session.py`: interactive text-to-text rehearsal of the live interviewer.
- `interviewer_latency_spike.py`: time to first token for the talker on OpenRouter (`--session <id>`).
- `judge_blueprints.py`: judges finished blueprints as a senior interviewer would (`DIMENSIONS`, `judge()`, `report()`).
- `prebuild_answer_keys.py`: builds missing answer keys ahead of prep (`--dry-run`, `--limit 20`, `--all`, `--round-type`, `--slug`, `--concurrency`, `--review-pending`); spends OpenRouter credit unless `--dry-run`.
- `eval_decision_gates.py`: evaluates a decision gate (would Jev have let us skip LLM calls without losing real work).
- `review_question_sample.py`: prints generated problems for human review.
- `deploy-worker.sh`: stages a clean copy of the service for LiveKit Cloud (`pnpm deploy:worker`; `livekit.toml` holds the agent id).
- `interviewer_sim_script.txt`, `interviewer_sim_activity.txt`: sample inputs for `python -m app.interviewer.simulate`.

## Invariants

- Scripts read real settings from the environment and may spend LLM, Exa or OpenRouter credit; check the docstring before running one.
- They use the service's own packages (`app.*`), so they must run with `apps/ai-service` as the working directory.

## Side Effects

- LLM and OpenRouter calls; MongoDB reads (blueprints, gate logs, question bank).
- `rehearse_flow.py` writes rehearsal records and judge files to the output paths given on its command line.
- `deploy-worker.sh` deploys the voice worker to LiveKit Cloud.

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
