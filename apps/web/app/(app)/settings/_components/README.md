# settings/_components

## Overview

Settings screens and shared rows.

## Interface

- `SettingsNav` / `SETTINGS_TABS` (left list from 1024px, pills below).
- `AccountSettings`: rename, sign-in method, revoke sessions, delete account, interview preferences (`useRenameUser`, `useRevokeAllSessions`, `useDeleteAccount`, `usePreferences`, `useUpdatePreferences`).
- `NotificationSettings` (`usePreferences`, `useUpdatePreferences`), `PrivacySettings` (also `useExportAccount`).
- `PrefRow` / `SettingRow`: label and meaning left, control right.

## Invariants

- Preferences are read and written through `features/account` hooks.

## Side Effects

- Mutations: rename, revoke all sessions, delete account, update preferences, export account data.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
