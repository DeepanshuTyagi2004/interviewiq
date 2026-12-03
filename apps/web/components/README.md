# components

## Overview

Shared React components for the web app. Route-specific UI lives in `_components/` next to each route; promote here only when three or more unrelated features need it.

## Subdirectories & Boundaries

- auth: [README](./auth/README.md) - client-side route gates (`RequireAuth`, `RequireAdmin`, `OnboardingGate`).
- ds: [README](./ds/README.md) - design-system primitives.
- hud: [README](./hud/README.md) - HUD styling layer over ds.
- layout: [README](./layout/README.md) - logo, theme toggle, app shell ([app-shell](./layout/app-shell/README.md)).
- mascot: [README](./mascot/README.md) - animated bars mascot.
- observability: [README](./observability/README.md) - admin run console.
- patterns: [README](./patterns/README.md) - page-level compositions.
- ui: [README](./ui/README.md) - shadcn/ui.
- visualizations: [README](./visualizations/README.md) - GitHub and LeetCode charts.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
