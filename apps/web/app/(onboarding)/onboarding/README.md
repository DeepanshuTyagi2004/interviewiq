# Onboarding Page

## Overview

Route `/onboarding`: `OnboardingPage` renders `OnboardingWizard` from `@/features/onboarding/components/OnboardingWizard` in a `Suspense` boundary.

## Interface

- `page.tsx` default export.

## Invariants

- `Suspense` is required: the wizard reads `?error=` (a failed GitHub connect) with `useSearchParams`.

## Side Effects

- All side effects are in the wizard.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
