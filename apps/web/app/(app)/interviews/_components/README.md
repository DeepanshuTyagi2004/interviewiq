# interviews/_components

## Overview

Booking and session list UI.

## Interface

- `BookingForm` (`useCreateSession`, `useJds`, `useLoops`, `useCurrentUser`; rejects slots in the past; hours from the shared `SLOT_HOURS`, 07:00 to 23:00 local), `SessionsList` (one action per row by status: join, rejoin, retry prep, open debrief), `RetryPrepButton` (`useRetryPrep`), `StatusPill` / `StatusChip` / `statusDotState`.

## Invariants

- Only a live round and prep in flight pulse; ready is steady, failed prep is an error.
- Server limits retries per hour; a 429 message says when to try again.
- The API's usage refusals (retake cooldown, open-bookings limit, used trial, too many attempts) show as toasts with the wording from `features/loops/errors`.
- On a self-serve trial the form shows the rounds left and disables booking at 0; with no trial it says nothing.

## Side Effects

- Mutations: create a session, retry prep.
- Joining links to the live room through `RoomLink`.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
