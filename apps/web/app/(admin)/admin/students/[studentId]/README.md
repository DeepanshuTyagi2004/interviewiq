# Student Detail

## Overview

Placeholder screen: renders `<ComingSoon>` from `@/components/ds/ComingSoon` inside `<main className="flex-1">`. Nothing is wired to the API yet. Planned feature: student detail (title shows `Student <studentId>`).

## Interface

- Route `/admin/students/[studentId]` (`page.tsx`, async `params: Promise<{ studentId: string }>`, awaited before use), default export renders `<ComingSoon title=...>`.

## Invariants

- Reachable only through the `(admin)` layout, which requires a signed-in admin.
- Keep it a Server Component until real data is added. Dynamic route params are async in Next.js 16.

## Side Effects

- None. No network calls, storage or mutations.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
