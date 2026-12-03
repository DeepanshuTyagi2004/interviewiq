# Onboarding Route Group

## Overview

Route group `(onboarding)`: a focused, app-menu-free shell. `layout.tsx` (`OnboardingLayout`) wraps children in `RequireAuth`, a header (`Logo`, `ThemeToggle`, `SignOutButton`) and a glass card containing `OnboardingGate`. Exports `metadata` ("Set up your profile").

## Interface

- `layout.tsx`.
- [`_components/`](./_components/README.md), [`onboarding/`](./onboarding/README.md).

## Invariants

- Signed-in users only.
- `OnboardingGate` sends users who already finished onboarding to the dashboard.
- The viewport is fixed (`h-dvh`); the wizard scrolls inside the card.

## Side Effects

- None in the layout.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
