# lib/utils

## Overview

Pure helpers.

## Interface

- `cn(...inputs)`: `clsx` then `tailwind-merge`.
- `formatDate`, `formatCurrency(amount, currency = "INR")`, `formatRelativeTime(input, now?)`, `initialsOf(name)` (max 2 letters, fallback `IQ`).
- `storage`: `get<T>`, `set`, `remove` over localStorage.
- `emailSchema`, `passwordSchema` (min 8), `Email` type (Zod).

## Invariants

- `storage.ts` is `"use client"` and returns `null` on the server; `storage.get` calls `JSON.parse` without a try/catch, so corrupt stored JSON throws.
- Date and currency formatting use the browser locale.

## Side Effects

- `storage` reads and writes localStorage. The rest is pure.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
