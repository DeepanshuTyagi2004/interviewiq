# scripts/dev

## Overview

Developer-only tooling for dev databases: seeding and auditing the JD-fit persona accounts, the blueprint prep audit, and clearing one user's interview data. Run from `apps/api` with `pnpm exec tsx --env-file=.env scripts/dev/<file>`.

## Interface

- `bootstrap.ts`: `withContainer(fn)` (real config, databases, container; closes on exit), `seeded(seed)` (deterministic PRNG).
- `user-id.ts`: `<email>`, prints the user id (read-only).
- `clear-interview-data.ts`: `<email-or-fragment> [--apply]`; dry run by default.
- `fitPersonas.ts`: `FIT_PERSONAS` (28), `PERSONA_EMAIL_DOMAIN`, `PERSONA_PASSWORD`, `personaEmail`.
- `seed-fit-personas.ts`: `[--apply | --remove]`; exports `githubFragment`, `leetcodeFragment`, `codeforcesFragment`, `personaFragments`.
- `audit-fit-personas.ts`: `--out=<dir>`; writes `fit-audit.md` and `fit-audit.json`.
- `bench-blueprints.ts`: flags `--list`, `--concurrency=N`, `--out=DIR` (default `.blueprint-audit`), `--only=<prefixes>`, `--minutes=30|35|40|45|draw` (default 45); writes `blueprint-audit.md` and `.json`.

## Invariants

- Writers are dry runs unless `--apply` is passed. Persona accounts get no connection rows, so weekly refresh never fetches their fabricated handles.
- `bench-blueprints.ts` needs the personas seeded and the AI service running; it never attaches to a session or touches the seen list.
- Run the persona audit after changing the JD-fit dictionary or targets, and the blueprint bench after changing selection, prompts or the bank.

## Side Effects

- `clear-interview-data.ts` with `--apply` deletes interview_sessions (Postgres), blueprint_seen (Mongo) and AI-service collections for the candidate (`AI_MONGODB_DATABASE`, default `interviewiq_intelligence`).
- `seed-fit-personas.ts` creates or refreshes accounts, profiles and fragments; `--remove` deletes via `accountDeletion`.
- Audits write report files to the chosen output directory; the bench calls the AI service.

## Verification

- Run: `pnpm --filter @interviewiq/api test` (vitest run)
