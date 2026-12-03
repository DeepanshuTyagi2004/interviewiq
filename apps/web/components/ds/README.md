# components/ds

## Overview

Design-system primitives for the monochrome redesign. `hud/` and `patterns/` wrap many of these, so some names appear in more than one folder.

## Interface

Barrel `index.ts` exports:

- `Card` (`CardTone`: default, stone, surface, stage, ink), `Chip`, `Stat`, `Meter`, `Count`, `Kbd`, `StatusDot` (+ `dotClass`, `DotState`), `SegmentBar` (+ `clampFilled`).
- `EmptyState`, `PageHeader`, `SectionHeader`, `ComingSoon`, `Carousel`.
- `Orb` (+ `orbVariant`), `SmokedIcon`, `CompanyArt`, `CompanyMark` (+ `markInitials`).
- `palette.ts`: `HUES`, `HUE_COUNT`, `hueIndex(seed)`, `tileBackground`, `TILE_SHADOW`.

## Invariants

- Only `Carousel.tsx` is `"use client"`; the rest are server-safe.
- Overlaps: `hud/` wraps ds `Card`, `SegmentBar`, `EmptyState`, `Kbd`, `Stat`, `StatusDot`; `patterns/` wraps ds `PageHeader`, `EmptyState`, `Stat`.
- `Orb` colour comes from the seed via `palette.ts`.

## Side Effects

- `Carousel` uses an effect and a reduced-motion media query. `ComingSoon` and `PageHeader` render `next/link`. Everything else is pure render.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
