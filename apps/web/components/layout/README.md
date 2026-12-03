# components/layout

## Overview

Shared layout pieces: brand logo, theme toggle, page scaffold class, and the app shell in [app-shell](./app-shell/README.md).

## Interface

- `Logo.tsx`: `LogoMark`, `Wordmark`, `Logo`.
- `ThemeToggle({ className })` and `useThemeSwitch()` (types `AppTheme`, a reveal origin).
- `page.ts`: `PAGE_SCAFFOLD` class string used by `RequireAdmin` and `ComingSoon`.
- [app-shell](./app-shell/README.md): signed-in shell.

## Invariants

- `ThemeToggle.tsx` and `useThemeSwitch.ts` are `"use client"`; `Logo.tsx` and `page.ts` are server-safe.
- The theme hook is shared with the account menu and sheet in the shell.

## Side Effects

- `useThemeSwitch` toggles the `dark` class on `<html>`, adds `theme-anim` (removed after 450 ms) and `theme-reveal`, and uses `document.startViewTransition` for a circular reveal unless reduced motion is on or the API is missing.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
