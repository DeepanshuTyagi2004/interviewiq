# help route

## Overview

`/help`: FAQs and keyboard shortcuts.

## Interface

- `page.tsx` default `HelpPage()`: FAQ card (`FAQS` imported from the marketing landing content) and a shortcuts card (`M`, Cmd/Ctrl+K, Esc).
- Subdirectories:
  - [_components](./_components/README.md): FAQ disclosure list.

## Invariants

- The shortcut list mirrors the real shortcuts in `AppShell`; update both together.

## Side Effects

- None.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
