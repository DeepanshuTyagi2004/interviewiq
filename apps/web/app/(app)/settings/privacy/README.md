# settings/privacy route

## Overview

`/settings/privacy`: Privacy and data settings page.

## Interface

- `page.tsx` default `SettingsPrivacyPage()` renders `PrivacySettings`.

## Invariants

- Thin wrapper; behaviour lives in `settings/_components`.

## Side Effects

- None directly.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
