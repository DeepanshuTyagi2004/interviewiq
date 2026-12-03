# Admin Routes (/admin)

## Overview

URL segment `/admin` for the TPO admin panel. It has no files of its own; each child folder is one section. Most are placeholders; only settings is built.

## Subdirectories & Boundaries

- [`batches/`](./batches/README.md): placeholder.
- [`dashboard/`](./dashboard/README.md): placeholder.
- [`drives/`](./drives/README.md): placeholder list plus `new` and `[driveId]`.
- [`reports/`](./reports/README.md): placeholder.
- [`settings/`](./settings/README.md): validation controls (built).
- [`students/`](./students/README.md): placeholder list plus `[studentId]` and `bulk-upload`.

## Invariants

- All routes inherit the `(admin)` layout's auth and admin gating.

## Side Effects

- None.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
