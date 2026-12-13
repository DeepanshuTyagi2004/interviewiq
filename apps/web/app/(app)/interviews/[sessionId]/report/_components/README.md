# interviews/[sessionId]/report/_components

## Overview

Report UI for every state: evaluating, failed, legacy, unscorable, ready.

## Interface

- `ReportView` (`useReport`, `useSession`, `useCurrentUser`), `ReportEvaluating`, `ReportUnscorable`, `OverviewCard`, `ScoreRail` (+ `useActiveSection`), `ScoreBuildUp` (+ `buildUpLine`, `BONUS_CAP`), `QuestionsSection`, `QuestionCard`, `CodeAnswer`, `BoardAnswer`, `DeliverySection`, `ConductSection`, `WorkOnSection`, `TranscriptSection`, `MomentLink`, `DisputeDialog` / `DisputeControl` (+ `MAX_DISPUTES`, `DISPUTE_MAX_CHARS`, `findDispute`, `disputeErrorMessage`).
- Helpers: `jumpToTurn`, `parseTurnRef`, `styles.ts` (`FOCUS_RING`, `PILL_BUTTON`, `ROW`).

## Invariants

- Report points in questions, work-on, delivery and conduct link to a transcript turn (`#turn-<id>`) through `MomentLink`.
- `ReportView` picks the body from `report.status` (`evaluating`, `failed`, `legacy`) and `report.outcome` (`unscorable`), else the ready layout. A failed report offers a retake with no cooldown.
- The next-round and retake call to action on `ScoreRail` is replaced by `InterviewAccessNote` when the user has no interview access (`interviewBlocked`); a retake link stays off until `retakeAfter` has passed (the button shows the date instead).
- On a track session the retake and next-round links go to that track with `?book=<nodeId>` (`loopBookHref`), so the booking is for that track's round and counts where it should. Only a session outside a track links to the plain booking form.
- Delivery notes come from words and timing only, never audio, and are observations, not labels.
- Dispute limits come from the API and are mirrored by `MAX_DISPUTES` and `DISPUTE_MAX_CHARS`; a re-check never lowers a score.
- Practice suggestions have no links because `/practice` has no problem route.

## Side Effects

- `useReport` polls the report: every 5 s while it is `evaluating` or a re-check is pending, every 30 s while it is `failed` (`REPORT_POLLING`). `ReportEvaluating` itself only renders the waiting state.
- `DisputeDialog` posts with `useCreateDispute`.
- `jumpToTurn` scrolls and highlights a turn for 2 s.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
