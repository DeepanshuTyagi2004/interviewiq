# integrations/platforms

## Overview

Handle-based collectors for Codeforces, AtCoder, CodeChef and takeUforward (TUF) plus a shared connection service. Analyzer specs are in [../../../docs/sources/platform-analyzers.md](../../../docs/sources/platform-analyzers.md).

## Interface

- `common.ts`: `PlatformCollector` (`validate`, `collect`), `PlatformSnapshot`, `LinkedProfile`, `PlatformProfileError`, `PLATFORM_REASONS`, `normalizePlatformHandle`, `linkedProfilesFrom`, `activityWindow`, `getText`, `getJson`, `storeFragment`, `USER_AGENT`.
- Collectors: `codeforces.ts` (`CodeforcesCollector`, `toCodeforcesFragment`), `atcoder.ts` (`AtCoderCollector`, `toAtCoderFragment`), `codechef.ts` (`CodeChefCollector`, `parseCodeChefProfile`), `tuf.ts` (`TufCollector`, `toTufFragment`, `flightPayload`, `payloadObject`).
- `service.ts`: `PlatformConnectionService` (`supported`, `list`, `connect`, `disconnect`, `runForConnectionId`, `refresh`, `discover`), `parseCodingPlatform`.
- Env: `CODEFORCES_URL`, `ATCODER_URL`, `ATCODER_PROBLEMS_URL`, `CODECHEF_URL`, `TUF_URL`, `TUF_API_URL`.

## Invariants

- `CODING_PLATFORMS` is CODEFORCES, CODECHEF, ATCODER, TUF; handles are validated per platform with regexes in `common.ts`.
- `storeFragment` hashes content: first insert is version 1, unchanged only touches fetchedAt, changed bumps the version.
- `discover` auto-connects linked profiles (TUF reports linked LeetCode or Codeforces handles; the other collectors return none).
- Public profile data only. HackerEarth is not collected.

## Side Effects

- Updates `platform_connection` (Postgres) and `profile_fragments` (Mongo); may call the LeetCode service for linked handles.
- Outbound GETs to the platform sites and AtCoder Problems.

## Verification

- Run: `pnpm --filter @interviewiq/api test` (vitest run)
