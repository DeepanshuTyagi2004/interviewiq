# settings/account route

## Overview

`/settings/account`: Account settings page.

## Interface

- `page.tsx` default `SettingsAccountPage()` renders `AccountSettings`.

## Invariants

- Thin wrapper; behaviour lives in `settings/_components`.

## Side Effects

- None directly.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
