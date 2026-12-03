# models

## Overview

Pydantic contracts shared across the service: interview briefs, raw experiences and extraction signals, parsed resumes, and the engineering-level enum.

## Interface

- `brief.py`: `RawExperience`, `FinalExperience`, `FinalRound`, `RoundDetail`, `Provenance`, `Geo`, `DataConfidence`, `GenerationStatus`, `RoundType`, `Difficulty`, `utcnow()`.
- `experience.py`: `RawExperience`, `ExtractedSignals`, `ExtractionResult`, `ProcessingMetadata`, `Source`, `ProcessingStatus`, `Outcome`.
- `resume.py`: `ParsedResume`, `Education`, `Experience`, `Project`, `ResumeLinks`.
- `engineering_levels.py`: `Level` (intern, fresher, sde1, sde2, sde3, staff, principal, distinguished), `normalize_legacy_level()`, `engineering_level_view()`.

## Invariants

- `Level` is the user-selected engineering level; it is separate from verbatim source seniority evidence (`app/levels.py`) and must match the API's enum.
- Known legacy aliases normalize on read; unknown old labels stay unset.

## Side Effects

- None; models only.

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
