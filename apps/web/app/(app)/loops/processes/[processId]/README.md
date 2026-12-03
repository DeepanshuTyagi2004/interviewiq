# loops/processes/[processId] route

## Overview

Legacy redirect for the process editor.

## Interface

- `page.tsx` default `OldProcessEditorPage({ params })` redirects to `/processes/<processId>` (URL-encoded).

## Invariants

- Async `params`; id is URL-encoded.

## Side Effects

- Redirect only.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
