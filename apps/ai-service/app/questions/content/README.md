# questions/content

## Overview

Per-problem content for the question bank (spec: `docs/question-bank.md`). DSA content is source-grounded: a reworded statement, the source's validated examples, hints and follow-ups, with generated reference solutions checked in a sandbox. Design, LLD and behavioural content is generated and marked `generated`.

## Interface

- `generate.py`: `generate_content()`, `generate_one()`, `build_content_llm_client()`, `apply_source_examples()`, `apply_inferred()`, `verify_dsa()`, constants `STATUSES`, `DSA_ROUNDS`.
- `models.py`: content models per round family (`DsaContent`, `SystemDesignContent`, `LldContent`, `BehaviouralContent`, `GeneratedEnvelope`, `Inferred`, ...), `content_model_for()`, `validate_content()`.
- `prompts.py`: `CONTENT_VERSION`, `build_content_prompt()`, `build_repair_prompt()`.
- `sandbox.py`: `run_reference()`, `run_collect()`, `same()`, `same_unordered()`, `SandboxResult`.
- `source_examples.py`: `load_source_statements()`, `parse_statements()`, `parse_examples()`, `SourceStatement`, `SourceExample`.

## Invariants

- Nothing unverified is ever stored: the repository (`app/db/repositories.py`, `UnverifiedContentError`) refuses it.
- No solutions are stored in the bank; a DSA reference solution is only used to check the source examples at generation time.
- Stored content is validated against the round family's model before it is written.

## Side Effects

- LLM calls through the routed content client.
- Runs generated Python reference code in a sandbox subprocess.
- Reads vendored source statement data from the questions data dir (`_DEFAULT_QUESTIONS_DATA_DIR` in `app/config.py`).

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
