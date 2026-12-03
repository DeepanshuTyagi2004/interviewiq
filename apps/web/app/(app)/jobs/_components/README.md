# jobs/_components

## Overview

Company library and role list UI.

## Interface

- `CompanyLibrary` (search, status filter, grid; `useJds`, `useJobCompanies`), `CompanyCard`, `CompanyTile`, `CompanyRoles` (one company's roles; `useJdFitList`, `useBreadcrumbNames`), `RoleCard`, `MatchPill` (+ `MatchFit`, `MATCH_TITLE`, `levelGapText`), `DepthMeter`.
- `library.ts`: `buildCompanyEntries`, `filterLibrary`, `depthOf`, `groupByLevel`, `isLiveJd`, `specializationLabel`, ...
- `roleFilters.ts`: `parseFilters`, `toSearchParams`, `matchesFilters`, `sortRoles`, `stackCounts`, `levelsOf`, `payText`, `yoeText`, `EMPTY_FILTERS`, `SORTS`.

## Invariants

- Everything shown is derived from API data (companies list, each JD's `dataAvailability`); no sample numbers.
- Role filter and sort state lives in the URL (`?q=&level=&spec=&stack=&minPay=&maxYoe=&researched=&sort=`) so views are shareable and Back works.
- `MatchPill` shows JD fit ("72% match", a capped stretch role reads "<=40% match"); it is fit only, never eligibility, and a role card renders without it while the match loads or fails.

## Side Effects

- Queries only; navigation to company and role pages.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
