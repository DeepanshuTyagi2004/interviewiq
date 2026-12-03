# research/normalize

## Overview

Pure normalization helpers for research data: identity, source classification, role titles, and merging grounded claims into draft snapshot fields. No I/O; safe to import anywhere.

## Interface

- `identity.py`: `slugify()`, `name_key()`, `domain_of()`, `find_possible_duplicates()`.
- `sources.py`: `classify_source()`, `SourceClass`, `is_relevant()`, `india_signal()`, `is_india_platform()`, `canonical_city()`, `role_section()`.
- `titles.py`: `title_key()`, `norm_text()`, `job_ids()`, `employment_from_title()`, `infer_role()`, `role_in_context()`, `role_section()`.
- `merge.py`: `evidence_field()`, `choose()`, `choose_list()`, `ctc_range()`, `ctc_observations()`, `observations_field()`, `parse_date()`, `vote_key()`, constants `TIER_WEIGHT`, `RECENCY_YEARS`, `STALE_FACTOR`.
- `text.py`: `clean()`, the shared text comparison form.

## Invariants

- `slugify()` must stay byte-identical to `apps/api/src/domain/slug.ts`.
- All functions are pure and deterministic.
- The relevance filter (`is_relevant`) runs before any LLM call.

## Side Effects

- None.

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
