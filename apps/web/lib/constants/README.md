# Constants

Constants live here, organized by module. One `index.ts` per module.

## Convention

- One file per module: `lib/constants/<module>/index.ts`.
- Export grouped objects, `as const`, named `<MODULE>_<CATEGORY>` (UPPER_SNAKE):
  `PROFILE_ENDPOINTS`, `PROFILE_QUERY_KEYS`, `PROFILE_POLLING`, `PROFILE_SYNC_STATUS`.
- Standard categories: `_ENDPOINTS`, `_QUERY_KEYS`, `_POLLING`, `_SYNC_STATUS`.
  Add others as needed; keep the `<MODULE>_<CATEGORY>` shape.
- Derive types from constants (`type T = (typeof X)[keyof typeof X]`) — never
  duplicate the literal union in a separate `type`.
- `shared/` holds app-global constants (`APP_CONFIG`, `ROUTES`, auth endpoints)
  behind one barrel: `import { ROUTES } from "@/lib/constants/shared";`.
- Import feature constants per module: `import { PROFILE_POLLING } from "@/lib/constants/profile";`.

## Known follow-up

API path prefixes are inconsistent: profile/auth use `/api/v1/...`, while
`interview`/`jobs` use bare `/interviews`, `/jobs`. Values were relocated
verbatim during the initial migration; normalizing the prefix is a separate task.

## Interface

`engineering-levels.ts` (this directory's own code):

- `EngineeringLevel` type, taken from the generated OpenAPI schema (type-only import).
- `ENGINEERING_LEVELS`: `intern`, `fresher`, `sde1`, `sde2`, `sde3`, `staff`, `principal`, `distinguished`.
- `ENGINEERING_LEVEL_OPTIONS`: `{ value, label }[]` for selects.
- `isEngineeringLevel(value)`, `normalizeLegacyLevel(value)` (read-compat aliases such as `junior`, `senior`; unknown returns `null`), `levelLabel(value)`.

Module directories:

- [admin](./admin/README.md): placeholder, no exports yet.
- [billing](./billing/README.md): placeholder, no exports yet.
- [blueprints](./blueprints/README.md): admin interview-prep blueprint console.
- [intelligence](./intelligence/README.md): scrape, briefs, question bank, admin users.
- [interview](./interview/README.md): session endpoints, round options, status labels.
- [jobs](./jobs/README.md): JD catalogue, companies, JD fit.
- [loops](./loops/README.md): loops, processes, targets.
- [observability](./observability/README.md): resume-parse benchmark endpoints.
- [onboarding](./onboarding/README.md): resume parse and candidate profile.
- [profile](./profile/README.md): profile and source connections.
- [report](./report/README.md): post-interview report and disputes.
- [research](./research/README.md): company-research console.
- [shared](./shared/README.md): `APP_CONFIG`, `ROUTES`, auth and user endpoints.

## Invariants

- The engineering-level enum is the single shared one (see the root CLAUDE.md); new writes use canonical values, aliases are accepted on read only.
- Constants are `as const` and types are derived from them.

## Side Effects

- None in this directory's own code; only `shared/config.ts` reads environment variables.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
