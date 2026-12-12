# components/auth

## Overview

Client-side route gates. Auth is backend-owned with an in-memory access token, so Next middleware cannot see it; these components do the gating.

## Interface

- `RequireAuth({ children })`: spinner while auth status is not `authenticated`; redirects to `/login?next=<path>` when `unauthenticated`.
- `RequireAdmin({ children })`: renders an "Admins only" card for non-admins; does not redirect.
- `OnboardingGate({ children })`: sends unfinished users to onboarding and finished users off it.
- `INTERVIEW_ACCESS_TEXT` and `InterviewAccessNote({ className })`: the "Ask an admin for interview access" note.
- `trialRoundsText(left)` and `TrialRoundsNote({ left, className })`: the free practice rounds left on a self-serve trial. Renders nothing when `left` is null, so nothing is promised while the trial setting is off.
- No barrel file.

## Invariants

- `RequireAuth`, `RequireAdmin`, `OnboardingGate` are `"use client"`; `InterviewAccessNote` and `TrialRoundsNote` are server-safe.
- `RequireAdmin` expects to sit under `RequireAuth`.
- `OnboardingGate` fails open if the `/me` request errors.
- UI gating only; the API enforces real access.

## Side Effects

- `RequireAuth`: 6 s timer to show "Still connecting" copy; `router.replace` to login.
- `OnboardingGate`: `router.replace` to onboarding (keeps `window.location.search` on the connections page for the GitHub OAuth result) or to the dashboard.
- Reads `useAuth` and `useCurrentUser`.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
