# interview-live/work

## Overview

The work area surfaces: the Monaco code editor and the Excalidraw board (both stay mounted), their adapters for interviewer edits, editor integrity rules, and the transcript and ask UI.

## Interface

- `WorkArea`, `CodeEditor` (`SNAPSHOT_DEBOUNCE_MS` 800), `DiagramBoard` (`SUMMARY_DEBOUNCE_MS` 800, `BACKUP_INTERVAL_MS` 10000), `ToolRail`, `AskPill`, `TranscriptBubbles`.
- `codeApi.ts`: `createCodeApi`. `boardApi.ts`: `createBoardApi`, `SNAPSHOT_MAX_SIDE` 1024.
- `editorIntegrity.ts`: `attachEditorIntegrity`, `NO_ASSIST_OPTIONS`, `CLIPBOARD_RULE_OPTIONS`. `monacoThemes.ts`: `defineIqThemes` (`iq-light`, `iq-dark`).

## Invariants

- No-assist editor options are always applied; F1 and Ctrl/Cmd+Space are no-ops. Clipboard rules apply only when `clipboardRulesActive()`.
- Interviewer edits run under `applying=true` so the editor ignores its own change events; highlights overlapping a candidate edit are removed.
- Board elements drawn by the interviewer carry `customData.author = 'interviewer'`; a corrupt backup is ignored silently.
- Unmount unregisters the code and board APIs and disposes listeners; board summary is sent only when it changes.

## Side Effects

- Sends `code.snapshot`, `code.highlight_added`, `typing.window`, `board.backup`, `board.summary` through the session; 10 s backup interval.
- Dynamic Excalidraw import, gzip via `CompressionStream`, Monaco theme registration, scroll writes.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
