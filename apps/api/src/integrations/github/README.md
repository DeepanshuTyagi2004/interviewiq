# integrations/github

## Overview

GitHub OAuth connection and the GraphQL collector that stores a GITHUB profile fragment.

## Interface

- `oauth.ts`: `GitHubOAuthService` (`buildAuthorizeUrl(userId)`, `completeConnection(code, state)`, `revokeGrant(accessTokenEnc)`), `GitHubOAuthSettings`.
- `oauthState.ts`: `OAuthStateService` (`issue(userId)`, `verify(state)`).
- `collector.ts`: `GitHubCollector.collectAndStore(connection)`, `GITHUB_GRAPHQL_QUERY`, `GITHUB_MERGED_PRS_QUERY`, `topPublicRepos`, `toGitHubFragmentJson`, `mergedPullRequests`.
- Env: `GITHUB_OAUTH_CLIENT_ID`, `GITHUB_OAUTH_CLIENT_SECRET`, `GITHUB_OAUTH_SCOPE`, `GITHUB_OAUTH_AUTHORIZE_URL`, `GITHUB_OAUTH_TOKEN_URL`, `GITHUB_OAUTH_CALLBACK_URL`, `GITHUB_API_URL`, `GITHUB_GRAPHQL_URL`, `GITHUB_TOKEN_KEY`.

## Invariants

- OAuth state is HMAC-SHA256 bound to user and timestamp; tampered values are rejected.
- The access token is AES-256-GCM encrypted at rest with `GITHUB_TOKEN_KEY` (`TokenCipher`).
- Collection is GraphQL only and includes merged PRs to other people's repos (open-source signal). Only public data.

## Side Effects

- Updates `github_connection` (Postgres) and upserts `profile_fragments` (Mongo).
- Outbound calls to GitHub OAuth (token exchange, revoke), REST and GraphQL.

## Verification

- Run: `pnpm --filter @interviewiq/api test` (vitest run)
