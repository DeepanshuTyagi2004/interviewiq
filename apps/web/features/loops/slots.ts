import type { InterviewSession } from "@/features/interview";

/** The first and last hourly start a candidate is offered, in their own timezone: 07:00 to 23:00. */
export const FIRST_SLOT_HOUR = 7;
export const LAST_SLOT_HOUR = 23;
/**
 * Bookable hourly slots (local time). The one list both pickers use: the track dialog and the ad-hoc
 * booking form. Mornings before college or work and late evenings are when most candidates practise, so
 * the window is wide. It is what the pickers offer, not a server rule: the API accepts any future slot
 * ("Start now" works at any hour) and enforces only a past slot, a clash and the booking limits.
 */
export const SLOT_HOURS: readonly number[] = Array.from({ length: LAST_SLOT_HOUR - FIRST_SLOT_HOUR + 1 }, (_, i) => FIRST_SLOT_HOUR + i);
/** Two interviews may not start within this many minutes of each other (mirrors the API). */
export const SLOT_MINUTES = 60;

export const startOfToday = (): Date => {
  const d = new Date();
  d.setHours(0, 0, 0, 0);
  return d;
};

export const addDays = (d: Date, n: number): Date => {
  const x = new Date(d);
  x.setDate(x.getDate() + n);
  return x;
};

export const slotAt = (day: Date, hour: number): Date => {
  const s = new Date(day);
  s.setHours(hour, 0, 0, 0);
  return s;
};

export const hourLabel = (h: number) => `${String(h).padStart(2, "0")}:00`;

/** Sessions that still hold a slot: not cancelled and not interrupted. */
export const holdsSlot = (s: Pick<InterviewSession, "status">) => s.status !== "CANCELLED" && s.status !== "ABORTED_TECHNICAL";

/** True if the candidate already has an interview whose start is within SLOT_MINUTES of `slot`. */
export function isSlotTaken(slot: Date, sessions: Pick<InterviewSession, "id" | "status" | "scheduledAt">[], ignoreId?: string): boolean {
  const ms = SLOT_MINUTES * 60_000;
  return sessions.some((s) => {
    if (!holdsSlot(s) || s.id === ignoreId) return false;
    const t = new Date(s.scheduledAt).getTime();
    return t > slot.getTime() - ms && t < slot.getTime() + ms;
  });
}

export const isPast = (slot: Date) => slot.getTime() <= Date.now();

/** "Thu 1 Oct · 10:00" */
export function slotText(d: Date): string {
  const day = d.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
  return `${day} · ${d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" })}`;
}
