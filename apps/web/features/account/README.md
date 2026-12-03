# account

## Overview

Account settings client: preferences, rename, revoke all sessions, JSON export and account deletion.

## Interface

- `api.ts`: `getPreferences`, `updatePreferences`, `renameUser`, `revokeAllSessions`, `exportAccount`, `deleteAccount` (under `/api/v1/users/me`).
- `hooks.ts`: `PREFERENCES_KEY`, `usePreferences`, `useUpdatePreferences`, `useRenameUser`, `useRevokeAllSessions`, `useExportAccount`, `useDeleteAccount`. `types.ts`: `Preferences`, `PreferencesPatch`, `DeleteAccountRequest`, `AccountExport`.

## Invariants

- `revokeAllSessions` and `deleteAccount` use `retryAuth: false`.
- Deletion is immediate and hard.
- The preferences PATCH response replaces the cache; the query runs only when authenticated.

## Side Effects

- Browser JSON download; cache writes and `qc.clear()`; `logout()` after revoke-all and delete.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
