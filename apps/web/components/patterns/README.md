# components/patterns

## Overview

Page-level building blocks that compose [ds](../ds/README.md) visuals and [ui](../ui/README.md) primitives.

## Interface

Barrel `index.ts` exports:

- `PageHeader`, `Section`, `SectionLabel`, `Panel`, `StatTile`, `StatRow`, `EmptyState`.
- `FormField` (uses `ui/label`), `DataTablePattern<T>` and `DataTableColumn<T>` (uses `ui/table`).
- `MonoPill` (tones: brand, ink, soft, ghost, alert), `FormattedLines`, `parseLines`, `renderInline`.

## Invariants

- No `"use client"` in this folder; components are server-safe unless a child is client-only.
- `PageHeader`, `EmptyState`, `StatTile` are thin wrappers over ds components of similar name.

## Side Effects

- None.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
