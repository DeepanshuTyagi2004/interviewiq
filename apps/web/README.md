# @interviewiq/web

## Overview
The InterviewIQ frontend: a Next.js 16 App Router app (React 19, TypeScript, Tailwind 3, shadcn/ui, TanStack Query v5, Zod) that serves the marketing site, auth and onboarding, the signed-in student app, the live interview room and the TPO admin panel. It is a pure client of `apps/api`: it owns presentation only, and every rule (gating, pass marks, cooldowns, readiness) is enforced by the API. Conventions are in [`CLAUDE.md`](./CLAUDE.md).

## Interface
- Root config and entry files in this folder:
  - `middleware.ts`: a pass-through `middleware()` with a `matcher` that skips `api`, `_next/static`, `_next/image` and static assets. It is kept as a hook point; auth gating does not happen here.
  - `next.config.ts`: when `API_PROXY_TARGET` is set, `rewrites()` proxies `/api/v1/*`, `/oauth2/*` and `/login/oauth2/*` to the API so calls are same-origin and the refresh cookie is first-party. With it unset there are no rewrites.
  - `tailwind.config.js` (class-based dark mode, content globs over `app`, `components`, `features`, `lib`), `postcss.config.js`, `eslint.config.mjs` (`eslint-config-next` core-web-vitals + typescript), `next-env.d.ts`.
  - `vitest.config.ts` (jsdom, `@` alias to this folder, excludes `tests/**`) and `vitest.setup.ts` (stubs for `ResizeObserver`, `matchMedia`, `MediaStream`, `getUserMedia`, fullscreen and `AudioContext`, plus a mock of the camera-check vision loaders).
  - `playwright.config.ts`: end-to-end specs in `tests/`, base URL `PLAYWRIGHT_BASE_URL` or `http://localhost:3000`.
- Subdirectories:
  - [app](./app/README.md): routes. The root layout and providers, plus the route groups `(marketing)`, `(auth)`, `(onboarding)`, `(app)`, `(admin)`, the webhook stubs and the OAuth callback.
  - [features](./features/README.md): cross-route feature logic (API calls, TanStack Query hooks, types, feature components), including the live interview room in `interview-live/`.
  - [components](./components/README.md): shared React components. Covers `ui/` (shadcn), design-system primitives (`ds/`, `hud/`, `patterns/`), the app shell (`layout/`), route gates (`auth/`), charts (`visualizations/`), run consoles (`observability/`) and the mascot.
  - [lib](./lib/README.md): non-visual code. Covers the `apiFetch` client and generated OpenAPI types, backend-owned auth (in-memory token, silent refresh), constants, providers, shared hooks, analytics and utilities.
  - [scripts](./scripts/README.md): codegen for the OpenAPI types and the live-workspace JSON schema.
  - [types](./types/README.md): a few hand-written shared types and env declarations.

## Invariants
- Auth is backend-owned (no NextAuth). The access token lives only in memory and the refresh cookie is httpOnly and scoped to `/api/v1/auth`, so route gating is client-side (`components/auth/RequireAuth` and friends). Never move the token to `localStorage` or `sessionStorage`.
- API types come from `packages/contracts/openapi.yaml` through `lib/api-client/generated/`. Never hand-write types that mirror API DTOs. Regenerate with `pnpm contracts:types` from the repo root.
- `NEXT_PUBLIC_API_URL` must match the API origin, and the API's `FRONTEND_URL`/CORS origin must point back here. Set `NEXT_PUBLIC_API_URL=""` when `API_PROXY_TARGET` proxies the API.
- No invented data: screens show honest empty states when the API has no value. Readiness is never a badge or certificate and never implies company endorsement. The descriptive profile summary carries no scores.
- The admin route group and the student app shell share no layout components.

## Side Effects
- HTTP to the API (`apiFetch`, Bearer token, one silent refresh on 401).
- Browser APIs in the live room: camera and microphone, fullscreen, screen-share checks, clipboard, Cache Storage for the on-device camera-check model files, and the LiveKit WebRTC connection.
- Analytics: PostHog when its key is set, and Vercel Analytics.
- `localStorage` and `sessionStorage` for UI preferences and step memory only (theme, sidebar state, onboarding step, post-login redirect).

## Verification
- Run: `pnpm --filter @interviewiq/web test` (vitest run). End-to-end: `pnpm --filter @interviewiq/web exec playwright test`.

---

## Next.js starter notes

This is a [Next.js](https://nextjs.org) project bootstrapped with [`create-next-app`](https://nextjs.org/docs/app/api-reference/cli/create-next-app).

### Getting Started

First, run the development server:

```bash
npm run dev
# or
yarn dev
# or
pnpm dev
# or
bun dev
```

Open [http://localhost:3000](http://localhost:3000) with your browser to see the result.

You can start editing the page by modifying `app/page.tsx`. The page auto-updates as you edit the file.

This project uses [`next/font`](https://nextjs.org/docs/app/building-your-application/optimizing/fonts) to automatically optimize and load [Geist](https://vercel.com/font), a new font family for Vercel.

### Learn More

To learn more about Next.js, take a look at the following resources:

- [Next.js Documentation](https://nextjs.org/docs) - learn about Next.js features and API.
- [Learn Next.js](https://nextjs.org/learn) - an interactive Next.js tutorial.

You can check out [the Next.js GitHub repository](https://github.com/vercel/next.js) - your feedback and contributions are welcome!

### Deploy on Vercel

The easiest way to deploy your Next.js app is to use the [Vercel Platform](https://vercel.com/new?utm_medium=default-template&filter=next.js&utm_source=create-next-app&utm_campaign=create-next-app-readme) from the creators of Next.js.

Check out our [Next.js deployment documentation](https://nextjs.org/docs/app/building-your-application/deploying) for more details.
