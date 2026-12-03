# linkedin

## Overview

Client for the user-uploaded LinkedIn "Save to PDF" import: status, upload for review, confirm-to-merge and remove, with error copy, a read-only merge preview and the canonical URL check.

## Interface

- `api.ts`: `LINKEDIN_ENDPOINT` (`/api/v1/users/me/linkedin`), `LINKEDIN_STATUS_KEY`, `getLinkedInStatus`, `importLinkedInPdf(file, signal)`, `confirmLinkedIn(id, sections, mergeProfile)`, `removeLinkedIn`.
- `errors.ts`: `linkedInError`. `merge-preview.ts`: `previewLinkedInMerge`, `MergePreview`. `provider.ts`: `linkedInSourceLabel`. `url.ts`: `canonicalLinkedInUrl`.
- `types.ts`: `LINKEDIN_SECTION_KEYS`, `LINKEDIN_PDF_MAX_BYTES` (5 MiB), `isSupportedSection`, schema aliases.

## Invariants

- Upload always sends `consent=true`; the size limit is re-enforced by the server.
- `previewLinkedInMerge` is read-only; only confirm merges. Headline is never overwritten; skills and achievements dedupe on normalized text; date conflicts skip the row.
- Only `https://(www.)linkedin.com/in/<handle>` URLs are accepted. Nothing is fetched from LinkedIn.

## Side Effects

- Upload creates a server draft; confirm merges into the profile; remove deletes the import and cancels in-flight imports. No query invalidation here; callers do it.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
