# resume

## Overview

Resume PDF handling for onboarding: text extraction that keeps formatting, a post-processing pass that restores bullet nesting, and an instrumented parse used by the admin observability console.

## Interface

- `extract.py`: `extract_text()`, `render_segments()`, `ResumeExtractError`.
- `formatting.py`: `restore_nesting()`.
- `tracked_parse.py`: `run_resume_parse()`, `start_resume_run()`, `PIPELINE`, `STEP_NAMES`.

## Invariants

- PDFs with too little text (`_MIN_USEFUL_CHARS`) fail with `ResumeExtractError` rather than reaching the LLM.
- Output is `ParsedResume` (`app/models/resume.py`).

## Side Effects

- One LLM call per parse (`build_resume_llm_client`).
- Tracked runs write to the in-memory run store (`app/jobs/pipeline_runs.py`), not to Mongo.

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
