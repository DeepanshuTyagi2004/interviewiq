# Admin Students

## Overview

Route `/admin/students`: a placeholder roster page (`AdminStudentsPage`) rendering `<ComingSoon title="Admin · Students" />`. Child routes cover one student and CSV bulk upload.

## Interface

- Route `/admin/students` (`page.tsx`).
- [`[studentId]/`](./%5BstudentId%5D/README.md): `/admin/students/[studentId]`.
- [`bulk-upload/`](./bulk-upload/README.md): `/admin/students/bulk-upload`.

## Invariants

- Gated by the `(admin)` layout.
- Placeholder only; no data access.

## Side Effects

- None.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
