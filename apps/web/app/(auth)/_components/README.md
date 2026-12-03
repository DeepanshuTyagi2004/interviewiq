# Auth Components (route-private)

## Overview

Forms and layout pieces shared by the login, signup, forgot-password, reset-password and verify-email pages. Auth is backend-owned: forms call `useAuth()` or `@/lib/auth/client`.

## Interface

- Layouts: `AuthSplit` (form beside `RoundsPanel`) and `AuthColumn` (single column).
- Forms (client): `SignInForm`, `SignUpForm`, `ForgotPasswordForm` (`requestPasswordReset`), `ResetPasswordForm` (`resetPassword`, reads `?token=`), `VerifyEmailStatus` (`verifyEmail`, reads `?token=`).
- Pieces: `AuthHeading`, `FormAlert` (`tone` error or success), `GoogleButton` and `OrDivider`, `PasswordInput` (show/hide), `SubmitButton`, `RoundsPanel` (rotating example process).
- `schemas.ts`: zod `signInSchema`, `signUpSchema`, `forgotPasswordSchema`, `resetPasswordSchema` and their value types.
- `errors.ts`: `authErrorMessage(err)` maps API error codes (`invalid_credentials`, `email_taken`, `use_google`, `rate_limited`, `invalid_token`) to copy.
- `useRedirectWhenSignedIn(to)` hook; re-exports `safeNextPath` from `@/lib/auth/next`.

## Invariants

- `?next=` is only honoured through `safeNextPath` (same-origin local paths).
- Forgot-password copy is identical whether or not the account exists.
- Password rules: 8-128 characters, not only spaces; the API is the authority.
- Sign-up errors `email_taken` and `use_google` attach to the email field; others show in `FormAlert`.
- Use "resume", never "résumé", in copy.

## Side Effects

- Calls the backend auth API (sign in, sign up, reset, verify) and starts the Google OAuth redirect via `login`.
- `verifyEmail` success invalidates the `["auth","me"]` query.
- `router.replace` navigation after success.
- `RoundsPanel` runs a timer unless reduced motion is on.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
