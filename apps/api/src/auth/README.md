# auth

## Overview

Backend-owned authentication: JWT access tokens, refresh tokens, email verification and reset tokens, email-and-password flows, Google OAuth, and the mailer seam.

## Interface

- `jwt.ts`: `JwtService` (`createAccessToken`, `verify`, `accessTokenSeconds`), `AuthPrincipal`.
- `refreshTokens.ts`: `RefreshTokenService` (`createRefreshToken`, `refresh`, `revoke`, `revokeAll`), `InvalidRefreshTokenError`.
- `emailTokens.ts`: `EmailTokenService` (`issue`, `peek`, `consume`), `EMAIL_TOKEN_TTL_MS`.
- `passwordAuth.ts`: `PasswordAuthService` (`register`, `login`, `verifyEmail`, `resendVerification`, `forgotPassword`, `resetPassword`); errors `EmailTakenError`, `UseGoogleError`, `InvalidCredentialsError`, `InvalidAuthTokenError`.
- `googleOAuth.ts`: `GoogleOAuthService` (`begin`, `complete`), `encodePending`, `decodePending`.
- `mailer.ts`: `Mailer` interface, `ConsoleMailer`, `AuthEmail`.

## Invariants

- JWT is HS256, issuer `interviewiq-backend`, sub is the user id, claims email, name, role; 60 s clock tolerance; role must be ADMIN, CANDIDATE or USER.
- Refresh and email tokens are random; only the SHA-256 is stored. Refresh rotation is one transaction that revokes the old token. Email tokens are single use: verify_email lasts 24 h, reset_password 1 h; `issue` invalidates older active tokens of the same purpose.
- Login of an unknown user or one without a password still runs `burnPasswordCheck`. `resetPassword` revokes all refresh tokens and marks email verified. `forgotPassword` returns immediately and sends in the background.
- Google uses PKCE S256 with a constant-time state check; userinfo must carry sub and email. Account linking rules live in [../services](../services/README.md) `UserService`.

## Side Effects

- Writes app_user, refresh_token, auth_token through repositories.
- Outbound HTTP to Google token and userinfo endpoints.
- `ConsoleMailer` logs the raw single-use link at info level (dev-only until a mail provider is chosen).

## Verification

- Run: `pnpm --filter @interviewiq/api test` (vitest run)
