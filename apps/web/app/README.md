# app (Next.js App Router root)

## Overview

The root of the web app's routes. `layout.tsx` is the one layout every page shares: fonts, global CSS and the client providers. Each route group below it has its own `layout.tsx` and shell, so the marketing site, auth pages, onboarding, the signed-in app and the admin panel look and behave independently without adding a URL prefix.

## Interface

- `layout.tsx` default export `RootLayout({ children })`, plus `metadata` (title "InterviewIQ").
  - Loads fonts `Inter` (`--font-inter`) and `Plus_Jakarta_Sans` (`--font-display`) from `next/font/google`, and `GeistMono` from `geist/font/mono`. Imports `./globals.css`.
  - Provider order, outermost first: `ThemeProvider` > `QueryProvider` > `AuthProvider` > `PostHogProvider` > page, with the `Toaster` from `@/components/ui/sonner` inside it.
  - Mounts `WakeServices` before the providers and Vercel `Analytics` after them.
- Subdirectories (route groups and plain segments):
  - [(marketing)](./(marketing)/README.md): public landing page (`/`) and `/about`, `/pricing`, `/for-colleges`, `/contact`.
  - [(auth)](./(auth)/README.md): `/login`, `/signup`, `/forgot-password`, `/reset-password`, `/verify-email`.
  - [(onboarding)](./(onboarding)/README.md): `/onboarding`, the focused onboarding wizard behind `RequireAuth` and `OnboardingGate`.
  - [(app)](./(app)/README.md): the signed-in student app (dashboard, jobs, loops, processes, interviews, profile, settings) and the admin-only `/intelligence` console.
  - [(admin)](./(admin)/README.md): `/admin/*`, the TPO admin panel behind `RequireAuth` and `RequireAdmin`. Most pages are placeholders today.
  - [api](./api/README.md): Next.js route handlers. Only the GitHub and Razorpay webhook stubs live here.
  - [auth](./auth/README.md): `/auth/callback`, where the Google OAuth flow lands before redirecting.

## Invariants

- Auth is backend-owned. There is no NextAuth or `[...nextauth]` route. The access token lives in memory (`AuthProvider`) and the refresh cookie is scoped to `/api/v1/auth`, so route gating happens on the client in each group's layout (`RequireAuth`, `RequireAdmin`, `OnboardingGate`), not in `middleware.ts`.
- `RootLayout` must keep `QueryProvider` outside `AuthProvider`, because auth clears the query cache on sign-in, sign-up and sign-out.
- Pages are Server Components by default. Dynamic `params` and `searchParams` are Promises and must be awaited (Next.js 16).
- Route-only UI goes in `_components/` folders. Cross-route logic goes in `apps/web/features/<name>/`.
- `app/api/` holds only webhooks, auth callbacks and BFF aggregation, never domain logic. Domain rules live in `apps/api`.
- The admin group and the student app shell share no layout components.

## Side Effects

- `WakeServices` sends a best-effort wake-up request to the API (`/api/v1/main/wake`) when the page loads, so services that scale to zero start early.
- `PostHogProvider` starts PostHog when its key is set, and Vercel `Analytics` sends page views.
- `ThemeProvider` reads and writes the theme in `localStorage`.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
