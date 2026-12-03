# linkedin

## Overview

Consented, stateless extraction from the candidate's own LinkedIn "Save to PDF" file. Nothing is fetched from LinkedIn and nothing is stored or logged.

## Interface

- `api.py`: `POST /linkedin/parse` (`linkedin_parse()`, internal key); raw PDF body.
- `pdf.py`: `profile_text()`, `LinkedInPdfError`, `MAX_PDF_BYTES`, `MAX_TEXT_CHARS`.
- `extract.py`: `validate_claims()`, `Claim`, `Claims`, `empty_profile()`, `ImportExtractError`, `SYSTEM`, `LABELS`, `FIELDS`.
- `url.py`: `canonical_profile_url()`.

## Invariants

- Rejects PDFs that are not LinkedIn's export (`422 linkedin_pdf_unrecognized`) and PDFs with no text layer (`422 linkedin_pdf_unreadable`).
- Emails and page footers are redacted before the LLM sees the text.
- Every extracted claim must pass the exact-quote evidence gate (`validate_claims`).
- `canonical_profile_url()` never fetches the supplied URL.
- Do not add scraping or third-party LinkedIn data providers.

## Side Effects

- One LLM extraction call per request; no persistence, no raw diagnostics.

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
