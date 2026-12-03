# rounds

## Overview

Round packs (spec `docs/superpowers/specs/2026-10-20-round-packs-design.md`, docs `docs/round-packs.md`): one shared interviewer, with the rules of each round type held in a pack. A shared base, a pack and a level overlay are merged into the versioned `rules` block stored on each blueprint. All pack texts are PRODUCT IP DRAFTS for owner review.

## Interface

- `pack.py`: `RoundPack`, `Flags`, `Words`, `TALKER_SECTIONS`, `TALKER_HEADINGS`, `MANAGER_TITLES`.
- `base.py`: `BASE_TALKER_TAIL`, `BASE_DIRECTOR_HEAD`, `COMMON_SIGNALS`.
- `compose.py`: `compose_talker()`, `compose_director()`, `compose_rules()`, `rules_of()`, `pack_for()`, `band_for()`, `RULES_VERSION`.
- Packs (each exports `PACK`): `dsa.py` (also online assessments' problem rules), `online_assessment.py`, `system_design.py`, `lld.py`, `behavioural.py`, `hiring_manager.py`.

## Invariants

- What every round shares lives in `base.py`; a pack holds only what differs.
- A behavioural part of a technical round runs on the behavioural pack's item rules (`_ITEM_RULE_PACKS`).
- The composed `rules` block is stored on the blueprint, so a stored blueprint replays with the rules it was prepared with.
- Pack text changes need an owner decision and a version bump.

## Side Effects

- None; pure text and data.

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
