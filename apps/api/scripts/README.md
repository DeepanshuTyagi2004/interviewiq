# scripts

## Overview

One-off and operational entry points: catalogue seeding, practice-template seeding, document migration, and a role-label correction. Data lives in [catalogue](./catalogue/README.md); dev tooling in [dev](./dev/README.md).

## Interface

- `seed-catalogue.ts`: `[--apply] [--only=a,b]`; upserts companies and publishes them via `CompanyEnrichmentService`.
- `seed-practice-profiles.ts`: `seedPracticeProfiles(db, {apply, only, at})`; CLI `[--apply] [--only=...]`.
- `migrate-documents-to-mongo.ts`: `pnpm migrate:documents [--dry-run] [--overwrite]`; wraps `migrateDocuments`; needs `DATABASE_URL`, `MONGODB_URI`.
- `correct-catalogue-roles.ts`: `[--apply]`; applies the hard-coded `CORRECTIONS` list.
- Children: [catalogue](./catalogue/README.md), [dev](./dev/README.md).

## Invariants

- Seed and correction scripts are dry runs unless `--apply`, and apply in one transaction.
- Seeding is idempotent: existing rows are updated in place or skipped (onConflictDoNothing); practice seeding leaves pay and hiring facts empty.
- The migration never writes to Postgres and keeps existing Mongo documents unless `--overwrite`.

## Side Effects

- Write `companies`, `job_descriptions`, `manual_jd_briefs`, `company_role_configs`, `company_enrichments` in Postgres; the migration writes `candidate_profiles` and `profile_fragments` in Mongo. `correct-catalogue-roles.ts` also bumps `companies.published_version` and `published_at`.

## Verification

- Run: `pnpm --filter @interviewiq/api test` (vitest run)
