# db/mongo

## Overview

MongoDB connection and the typed collection registry for document data (candidate profiles, profile fragments, round reports, scoring and LinkedIn import state).

## Interface

- `client.ts`: `connectMongo(uri, database)` (10 s server selection timeout, appName `interviewiq-api`, pings), `collections(db)`, `ensureMongoIndexes(c)`, `MongoCollections`.
- Document types: `CandidateProfileDoc`, `ProfileFragmentDoc`, `BlueprintSeenDoc`, `RoundReportDoc`, `UserPreferencesDoc`.
- Collections: candidate_profiles, profile_fragments, blueprint_seen, user_preferences, round_reports, profile_scoring_settings, profile_score_snapshots, profile_scoring_jobs, profile_scoring_leases, profile_scoring_semantic_assessments, profile_scoring_company_kb, profile_scoring_assessment_runs, linkedin_import_drafts, linkedin_import_locks, validation_controls.

## Invariants

- Unique indexes: profile_fragments (userId, source), blueprint_seen (candidateId, slug), round_reports (sessionId, version). Index on round_reports.candidateId.
- TTL indexes (expireAfterSeconds 0) on linkedin_import_drafts.expiresAt and linkedin_import_locks.expiresAt.
- round_reports versions are append-only; user_preferences stores only changed leaves.

## Side Effects

- `connectMongo` opens a connection and pings the database.
- `ensureMongoIndexes` creates indexes (at boot and from `migrateDocuments`).

## Verification

- Run: `pnpm --filter @interviewiq/api test` (vitest run)
