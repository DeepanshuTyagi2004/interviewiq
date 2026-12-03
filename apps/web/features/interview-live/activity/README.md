# interview-live/activity

## Overview

Turns what the candidate does in the workspace (typing, caret, pointer, board shapes, panel quotes, focus) into batched `activity.batch` messages for the interviewer.

## Interface

- `ActivityProvider`, `useActivity` (returns `{ record }`), `ActivityPane`.
- `batcher.ts`: `ActivityBatcher`, `trimBatch`, `FLUSH_MS` 500, `MAX_BATCH_BYTES` 4096.
- `boardActivity.ts`: `createHitTester`, `hitTest`, `shapeEvents`. `codeActivity.ts`: `attachCodeActivity`, `editEvents`, `codePointer`, `caretEvent`, `createStarterSwapGuard`. `panelActivity.ts`: `quoteAtPoint`, `quoteFromText`, `selectedTextIn`.
- `provenance.ts`: `createProvenance`, `classifyChange`, `isUnattributed`. `text.ts`: `wellFormed`, `capCodePoints`.

## Invariants

- A batch holds at most 60 events and 4096 characters of JSON; oldest pointer events drop first.
- Repeated pointer targets are dropped; edits from one range within 300 ms merge; inserted text is capped at 200 code points.
- Interviewer-applied edits and whole-model flushes are never reported as candidate activity; interviewer shapes and bound text labels are skipped.
- A change is typed only if a key was pressed within 150 ms and it is 16 chars or fewer; 30+ chars with no attribution count as unattributed.
- `stop()` discards buffered events; text is cut by code point so emoji are never split.

## Side Effects

- A 500 ms timer whenever events are buffered; the only send path is `session.send({type:'activity.batch'})`, errors swallowed.
- Subscribes to Monaco editor events through injected interfaces; uses `document.createRange`.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
