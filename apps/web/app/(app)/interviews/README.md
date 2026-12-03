# interviews route

## Overview

`/interviews`: mock interviews hub with booking form and the user's sessions.

## Interface

- `page.tsx` default `InterviewsPage({ searchParams })` parses `?jd=&round=` via `parseBookingPrefill` and renders `BookingForm` (re-keyed on the prefill) beside `SessionsList`.
- Subdirectories:
  - [[sessionId]](./[sessionId]/README.md): `/interviews/[sessionId]`: one session and its next step.
  - [_components](./_components/README.md): Booking and session list UI.

## Invariants

- Bad prefill values are ignored.
- Booking, retry and going live require the CANDIDATE or ADMIN role (enforced by the API).

## Side Effects

- None directly.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
