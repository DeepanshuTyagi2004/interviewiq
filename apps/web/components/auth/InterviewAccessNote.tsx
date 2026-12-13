/** Shown instead of an interview action (book, reschedule, retake, join) when the account has no interview access. */
export const INTERVIEW_ACCESS_TEXT = "Ask an admin for interview access";

export function InterviewAccessNote({ className = "" }: { className?: string }) {
  return <p className={`m-0 text-[12.5px] leading-[1.5] text-ink-3 ${className}`}>{INTERVIEW_ACCESS_TEXT}</p>;
}

/** What an account on the self-serve trial has left. The server sends a count only to such an account. */
export function trialRoundsText(left: number): string {
  if (left <= 0) return "You have used your free practice rounds. Ask an admin for interview access to book more.";
  return left === 1 ? "You have 1 free practice round left." : `You have ${left} free practice rounds left.`;
}

/** Beside a booking action, for an account on the self-serve trial; renders nothing for every other account. */
export function TrialRoundsNote({ left, className = "" }: { left: number | null | undefined; className?: string }) {
  if (left === null || left === undefined) return null;
  return <p className={`m-0 text-[12.5px] leading-[1.5] text-ink-3 ${className}`}>{trialRoundsText(left)}</p>;
}
