# admin-validation-controls

## Overview

Admin client for two boolean validation switches.

## Interface

- `getValidationControls`, `patchValidationControl(key, value)`, `VALIDATION_CONTROLS_ENDPOINT` (`/api/v1/admin/validation-controls`).
- Types: `ValidationControlKey` (`linkedinImportEnabled` | `requireSectionReview`), `ValidationControlSettings`, `ValidationControlsResponse`.

## Invariants

- Each PATCH sends one key and uses `retryAuth: false`; the response is the full settings. The API omits the internal `updatedBy` field.

## Side Effects

- PATCH mutates server settings; no client cache handling here (no hooks file).

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
