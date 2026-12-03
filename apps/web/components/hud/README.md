# components/hud

## Overview

A "HUD" styling layer over the [ds](../ds/README.md) primitives, kept for screens built in that look.

## Interface

Barrel `index.ts` exports:

- `HudCard` (+ `HudGlow`, `spotlightMove`), `HudEmpty({ tag, title, hint })`, `Readout` (alias of ds `Stat`).
- `SegmentMeter` (wraps ds `SegmentBar`, ignores `tone`; re-exports `clampFilled`), `StatusDot` (`srLabel`), `Kbd`, `Count` and `padCount`.
- `scope.tsx`: `HUD_CLASS` (`iq-hud`), `useHudScope`, `HudScope`, `HudZoomOff`.

## Invariants

- `HudCard.tsx` and `scope.tsx` are `"use client"`.
- Primitives come from `@/components/ds/*`; do not fork them here.

## Side Effects

- `useHudScope` and `HudScope` add and remove the `iq-hud` class on `document.documentElement`.
- None from `HudCard`: `spotlightMove` and the `spotlight` prop are no-op compatibility shims, `HudEmpty` ignores `tag` and `HudZoomOff` renders nothing.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
