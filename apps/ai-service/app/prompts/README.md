# prompts

## Overview

Versioned prompt templates for brief generation, question enrichment and resume parsing. Drafts pending human review (product IP). Company research prompts live in [research/](./research/README.md).

## Interface

- `extract_source.py`: `EXTRACT_VERSION`, `EXTRACT_SYSTEM`, `build_extract_prompt()`.
- `aggregate_experience.py`: `AGGREGATE_VERSION`, `AGGREGATE_SYSTEM`, `build_aggregate_prompt()`.
- `enrich_question.py`: `ENRICH_VERSION`, `ENRICH_SYSTEM`, `build_enrich_prompt()`.
- `parse_resume.py`: `RESUME_VERSION`, `RESUME_SYSTEM`, `build_parse_resume_prompt()`.
- Subdirectory: [research/](./research/README.md).

## Invariants

- Bump the version constant when wording changes; processed documents record it.
- Builders are pure functions of their inputs.

## Side Effects

- None.

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
