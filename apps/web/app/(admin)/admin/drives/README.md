# Admin Drives

## Overview

Route `/admin/drives`: a placeholder list page (`AdminDrivesPage`) rendering `<ComingSoon title="Admin · Drives" />`. Child routes cover creating and viewing a single drive.

## Interface

- Route `/admin/drives` (`page.tsx`).
- [`new/`](./new/README.md): `/admin/drives/new`.
- [`[driveId]/`](./%5BdriveId%5D/README.md): `/admin/drives/[driveId]`.

## Invariants

- Gated by the `(admin)` layout.
- Placeholder only; no data access.

## Side Effects

- None.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
