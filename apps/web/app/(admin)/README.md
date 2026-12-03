# Admin Route Group

## Overview

Route group `(admin)` with its own shell for the TPO admin panel. It is kept separate from the student app shell. `layout.tsx` (`AdminLayout`) wraps children in `RequireAuth`, then `RequireAdmin`, then `HudScope`, inside `<div className="flex-1 flex">`.

## Interface

- `layout.tsx`: default export `AdminLayout({ children })`.
- [`admin/`](./admin/README.md): the `/admin/*` routes.

## Invariants

- Admins only: `RequireAuth` then `RequireAdmin` ('Admins only' is shown otherwise).
- The admin shell must not share components with the student app shell.

## Side Effects

- None directly; auth guards read the auth context.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
