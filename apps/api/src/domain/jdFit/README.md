# domain/jdFit

## Overview

Pure, rules-only JD-fit scorer: turns a user's resume, GitHub and coding-platform data into a `FitProfile` and scores it against a JD over five weighted parts. No LLM, no storage. See [../../../docs/jd-fit.md](../../../docs/jd-fit.md).

## Interface

- `config.ts`: `JD_FIT_CONFIG` (version `jd-fit-v1`), `FIT_PART_KEYS` (skills, domain, role, experience, round_topics), `JdFitConfig`, `FitPartKey`.
- `profile.ts`: `buildFitProfile(input, config?)`, `FitProfileInput`.
- `engine.ts`: `scoreJdFit(profile, jd, config?)`, `levelGap(user, jd, config?)`.
- `tagger.ts`: keyword and tag helpers (`tagText`, `tagItem`, `canonicalSkill`, `matchInList`, `matchInText`, `jdDomains`, `jdRoles`, `roundTopicTags`, `platformTopicTags`, `isGeneralDsaTopic`, `isCodingRound`, `companyKey`, `catalogueEmployer`, `normalizeTerm`, `findKeyword`).
- `vocabulary.ts`: `DOMAINS`, `ROLES`, `SPECIALIZATION_ROLES`, `SKILLS`, `DSA_TOPICS`, `GENERAL_DSA_TOPICS`, `GENERIC_SECTORS`, `NON_SKILL_STACK_TERMS`.
- `types.ts`: `FitResult`, `FitPart`, `FitPartStatus` (scored, missing, dropped), `LevelGap` (none, stretch, below, unknown), `FitProfile`, `FitJd`, `FitRound`, `FitEvidence`, `TagHit`.

## Invariants

- Each level's weight row sums to 100.
- Score is `round(100 * levelFactor * weighted sum / counted weights)`; dropped parts leave the denominator, missing parts count 0.
- A JD 2+ levels above the user is capped at `stretchCap` 40; below-level JDs multiply by 0.85 (one level) or 0.7 (two or more); over-experience decays to a 0.5 floor.
- Fit only: never blended with the profile score, never worded as eligibility.
- Changing the vocabulary or targets means re-running the persona audit in [../../../scripts/dev](../../../scripts/dev/README.md).

## Side Effects

- None; pure and deterministic. Reuses `experienceMonths`, `readmeTemplate`, `INTERNSHIP_TITLE` from [../profileScoring](../profileScoring/README.md) and a type from db/mongo.

## Verification

- Run: `pnpm --filter @interviewiq/api test` (vitest run)
