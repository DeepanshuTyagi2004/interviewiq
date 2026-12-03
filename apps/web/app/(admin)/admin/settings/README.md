# Admin Settings

## Overview

Route `/admin/settings`: wraps `ValidationControlsPanel` in a second `RequireAdmin` check.

## Interface

- Route `/admin/settings` (`page.tsx`, `AdminSettingsPage`).
- [`_components/`](./_components/README.md): `ValidationControlsPanel`.

## Invariants

- Admin only (layout plus its own `RequireAdmin`).
- The panel anchors at `#validation-controls`.

## Side Effects

- None directly; the panel calls the API.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
