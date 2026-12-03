# lib/auth

## Overview

Backend-owned auth on the client: an in-memory access token, silent refresh through an httpOnly cookie, and the `AuthProvider` context. No NextAuth.

## Interface

- `AuthProvider` and `useAuth()` (throws outside the provider); `AuthStatus` is `loading | authenticated | unauthenticated`. The context has `status`, `isAuthenticated`, `isLoading`, `login(next)`, `signIn`, `signUp`, `logout`.
- `client.ts`: `loginWithGoogle`, `refreshSession()` (`"ok" | "signed-out" | "unreachable"`), `refresh()`, `logout()`, `registerWithPassword`, `loginWithPassword`, `verifyEmail`, `requestPasswordReset`, `resetPassword`.
- `token-store.ts`: `getAccessToken`, `getExpiresAt`, `setAccessToken(token, expiresInSec)`, `clearAccessToken`.
- `next.ts`: `safeNextPath`, `rememberNext`, `consumeNext`.

## Invariants

- The access token lives only in module memory, never localStorage or sessionStorage.
- A 5xx, 429 or network error from refresh is `"unreachable"`, never a sign-out; retry backs off 2 s doubling to 30 s. Refresh is scheduled 60 s before expiry.
- `signIn`, `signUp` and logout clear the TanStack Query cache so accounts never share data.
- `safeNextPath` only allows same-origin paths (rejects `//`, `/\`, absolute URLs); fallback is the dashboard.
- Known gaps: `client.ts` `logout()` has no catch, so a network failure skips the cache clear and status update in `AuthProvider.logout`; `refreshSession` parses JSON outside a try.

## Side Effects

- Network calls to `/api/v1/auth/*` and the Google OAuth URL (via `window.location.href`).
- sessionStorage key `iq-auth-next` (failures swallowed); refresh and retry timers; `queryClient.clear()`.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
