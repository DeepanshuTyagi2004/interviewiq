# prompts/research

## Overview

Prompt text for the company research pipeline (`app/research/`). Every prompt here is a DRAFT for human review before production use (prompts are product IP). Each prompt module except `evidence.py` exposes a `PROMPT_NAME`, a `PROMPT_VERSION` and a `SYSTEM` string (`evidence.py` has `BASE_SYSTEM` and `REPAIR_VERSION` instead), so a saved trace or fixture can say which wording produced it.

## Interface

- `company_profile.py`: `PROMPT_NAME`, `PROMPT_VERSION` (v3, overview-only), `FIELDS`, `SYSTEM`.
- `company_compensation.py`: culture evidence prompt (`FIELDS`, `SYSTEM`, `REVIEW_SITES`); role-level CTC belongs to the roles prompt.
- `company_roles.py`: role discovery and per-role detail (`FIELDS`, `SYSTEM`).
- `resolve_company.py`: company identity resolution (`SYSTEM`, `build_user()`).
- `evidence.py`: shared extraction contract: `BASE_SYSTEM`, `system_for()`, `build_user()`, `SNIPPET_CHARS`, and the repair pair `REPAIR_SYSTEM`, `build_repair_user()` (`REPAIR_VERSION`).

## Invariants

- Prompts are plain strings and pure builder functions; they never call a model or read settings.
- Changing wording means bumping the module's version constant; old fixtures (record/replay) then need re-recording.
- Extraction prompts demand source-bound claims; grounding happens in `app/research/nodes/evidence.py`, not here.

## Side Effects

- None. Import-time constants only.

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
