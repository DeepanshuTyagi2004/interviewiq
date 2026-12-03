# components/layout/app-shell

## Overview

The signed-in app shell: sidebar (248 px, 64 px rail, sheet under 1024 px), top bar, breadcrumbs, command menu, account menu and banners.

## Interface

- `AppShell({ children })`: shortcuts `M` (toggle sidebar), Ctrl/Cmd+K (search), Esc.
- `Sidebar`, `SidebarInvite`, `TopBar`, `Breadcrumbs`, `useBreadcrumbNames`, `BreadcrumbNamesContext`, `CommandMenu`, `AccountMenu`, `AccountSheet`, `VerifyEmailBanner({ email })`, `AnnouncementStrip`.
- `nav.ts`: `APP_NAV`, `HELP_NAV`, `navFor(isAdmin)`, `navGroupsFor(isAdmin)`, `isActivePath`, `titleForPath`.
- `breadcrumbs.ts`: `breadcrumbsForPath(pathname, names)`.
- `announcement.ts`: `ANNOUNCEMENT` (currently `null`), `ANNOUNCEMENT_KEY`, `INVITE_KEY`, dismissal helpers.
- `useSidebarCollapsed.ts`: `SIDEBAR_COLLAPSED_KEY`, `parseCollapsed`, `useSidebarCollapsed`.
- No barrel file.

## Invariants

- `AppShell` does not gate access; the route group wraps it in `RequireAuth` and `OnboardingGate`.
- Shell shortcuts are off on `/interviews/:id/live`; that route and `/processes/:id` are full-bleed.
- Keys typed in inputs, textareas, selects and menus are ignored.
- `nav.ts`, `breadcrumbs.ts`, `announcement.ts` are server-safe; the components and hook are `"use client"`.
- Keep this shell independent of the admin panel shell.

## Side Effects

- localStorage keys `iq.sidebar.collapsed`, `iq.announcement.dismissed`, `iq.invite.dismissed` (access wrapped in try/catch).
- Window keydown and `matchMedia` listeners.
- `VerifyEmailBanner` POSTs the resend-verification endpoint and shows a toast.
- `CommandMenu` loads JDs and navigates with the router; sign-out calls `logout()` then goes to login.
- `AppShell` calls `useHudScope`, which adds `iq-hud` to `<html>`.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
