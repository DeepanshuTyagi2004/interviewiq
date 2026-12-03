# settings route

## Overview

Settings area: shared layout with a sub-nav; each section is its own route.

## Interface

- `layout.tsx` default `SettingsLayout({ children })`: `PageHeader` plus `SettingsNav` beside the content (max width 820px).
- Subdirectories:
  - [_components](./_components/README.md): Settings screens and shared rows.
  - [account](./account/README.md): `/settings/account`: Account settings page.
  - [billing](./billing/README.md): `/settings/billing`: static billing page.
  - [notifications](./notifications/README.md): `/settings/notifications`: Notifications settings page.
  - [privacy](./privacy/README.md): `/settings/privacy`: Privacy and data settings page.

## Invariants

- Nav entries come from `SETTINGS_TABS` (Account, Notifications, Privacy & data, Billing & plan).

## Side Effects

- None directly.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
