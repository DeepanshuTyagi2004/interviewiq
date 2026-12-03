# components/mascot

## Overview

The animated "bars" mascot (logo bars, alive) and its geometry data.

## Interface

- `BarsMascot({ mood, form, size, once, label, className })`.
- `forms.ts`: types `MascotForm` (`trio`, `hopper`, `jelly`, `bloom`) and `MascotMood` (`idle`, `listening`, `thinking`, `laughing`, `oops`, `speaking`); `MORPH_LOOP`, `FORM_HOLD_MS` (3600), `MORPH_MS` (900), `nextForm`, `FORM_GEOMETRY`, `DOTS_GEOMETRY`, `geometryFor(form, mood)`.

## Invariants

- `BarsMascot.tsx` is `"use client"`; `forms.ts` is pure data and helpers.
- Respects `prefers-reduced-motion`.

## Side Effects

- `window.setInterval` cycles forms; `setTimeout` settles when `once` is set; a reduced-motion media-query listener. All cleaned up on unmount.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
