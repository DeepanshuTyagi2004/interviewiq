# db

## Overview

Database layer: Postgres in [./pg](./pg/README.md), MongoDB in [./mongo](./mongo/README.md), plus a one-off migration helper.

## Interface

- `migrateDocuments({ query, mongo, dryRun?, overwrite?, warn? })` in `migrateDocuments.ts`; types `SqlQuery`, `MigrationReport`. Copies legacy Postgres `candidate_profile` and `profile_fragment` rows into Mongo `candidate_profiles` and `profile_fragments`.
- Children: [pg](./pg/README.md), [mongo](./mongo/README.md).

## Invariants

- Postgres is read-only in the migration. Default write is `$setOnInsert`, so existing Mongo documents are kept; `overwrite` uses replaceOne.
- Fragment data is key-sorted (`sortDeep`) so stored hashes still match. Unknown fragment sources are skipped with a warning; missing source tables are reported as skipped.

## Side Effects

- Unless `dryRun`: runs `ensureMongoIndexes` and bulk-writes to Mongo.
- Read-only SQL on Postgres.

## Verification

- Run: `pnpm --filter @interviewiq/api test` (vitest run)
