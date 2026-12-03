# integrations/leetcode

## Overview

Username-based LeetCode collector over the public GraphQL endpoint, with hash-skip storage of a LEETCODE fragment.

## Interface

- `service.ts`: `normalizeLeetCodeUsername(raw)` (accepts profile URLs), `LeetCodeService` (`connect`, `disconnect`), `LeetCodeCollectionJob` (`runForConnectionId(id)`, `refresh`).
- `collector.ts`: `LeetCodeCollector` (`validateProfile`, `collectAndStore`), `toLeetCodeFragmentJson`, queries `VALIDATE_QUERY`, `PROFILE_QUERY`, `CONTEST_QUERY`, `RECENT_QUERY`, `HISTORY_QUERY`, type `CollectResult` (STORED, UNCHANGED, NULL_USER).
- `errors.ts`: `LEETCODE_REASONS`, `LeetCodeReason`, `LeetCodeProfileError`.
- Env: `LEETCODE_GRAPHQL_URL`.

## Invariants

- A failed refresh leaves the fragment untouched and sets the connection to FAILED.
- A fragment is written only when its content hash changes.
- Activity windows: 364 days for weeks, 30 days for last30.

## Side Effects

- Updates `leetcode_connection` (Postgres) and `profile_fragments` (Mongo); outbound POST to LeetCode GraphQL.

## Verification

- Run: `pnpm --filter @interviewiq/api test` (vitest run)
