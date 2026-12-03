# settings/notifications route

## Overview

`/settings/notifications`: Notifications settings page.

## Interface

- `page.tsx` default `SettingsNotificationsPage()` renders `NotificationSettings`.

## Invariants

- Thin wrapper; behaviour lives in `settings/_components`.

## Side Effects

- None directly.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
