# Admin Settings Components (route-private)

## Overview

Holds `ValidationControlsPanel`, the one real admin screen: toggles for LinkedIn PDF import and section review, persisted by the API.

## Interface

- `ValidationControlsPanel` (client component): loads settings with TanStack Query (key `["admin","validation-controls"]`, `getValidationControls`) and saves each switch with `patchValidationControl(key, value)` from `@/features/admin-validation-controls/api`.
- Controls: `linkedinImportEnabled` (turning it off asks for confirmation through `ConfirmationDialog`) and `requireSectionReview`.
- Uses `Switch`, `Card`, `Button`, `useCurrentUser` (for the "updated by" label), `sonner` toasts and a status/error line.

## Invariants

- Optimistic update: the switch flips at once and is rolled back to the previous value if the PATCH fails.
- Only one control saves at a time (`savingKey` blocks other changes).
- Disabling `linkedinImportEnabled` must be confirmed; enabling needs no confirmation.
- Types come from `@/features/admin-validation-controls/types`; do not hand-write them here.

## Side Effects

- HTTP GET and PATCH to the API validation-controls endpoint.
- Writes the TanStack Query cache entry after a save.
- Shows toasts.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
