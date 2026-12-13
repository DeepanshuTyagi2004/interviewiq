import { ApiFetchError } from "@/lib/api-client/errors";

/** The API states a retake date as `after YYYY-MM-DD` and a next-start time as `after YYYY-MM-DDTHH:MMZ`. */
function dateIn(message: string): Date | null {
  const m = message.match(/after (\d{4}-\d{2}-\d{2})(T\d{2}:\d{2}Z)?/);
  if (!m) return null;
  const d = new Date(m[2] ? `${m[1]}${m[2]}` : `${m[1]}T00:00:00Z`);
  return Number.isNaN(d.getTime()) ? null : d;
}

const dayText = (d: Date) => d.toLocaleDateString(undefined, { day: "numeric", month: "short", timeZone: "UTC" });
const timeText = (d: Date) => d.toLocaleString(undefined, { weekday: "short", hour: "2-digit", minute: "2-digit" });

/** The server's limits on booking and going live, in words a person can act on; null for any other error. */
export function limitError(err: unknown): string | null {
  if (!(err instanceof ApiFetchError)) return null;
  switch (err.code) {
    case "round_cooldown": {
      const from = dateIn(err.message);
      return from
        ? `This round is in its retake cooldown. You can book it again after ${dayText(from)}.`
        : "This round is in its retake cooldown. Its report shows when you can book it again.";
    }
    case "open_bookings_limit": return "You have reached the limit of booked interviews that have not started. Take or cancel one, then book again.";
    case "trial_rounds_used": return "You have used your free practice rounds. Ask an admin for interview access to book more.";
    case "live_rounds_limit": {
      const next = dateIn(err.message);
      return next
        ? `You have reached the limit of live rounds in 24 hours. You can start the next one after ${timeText(next)}.`
        : "You have reached the limit of live rounds in 24 hours. Try again later.";
    }
    case "rate_limited": return "Too many attempts. Wait a few minutes and try again.";
    default: return null;
  }
}

/** Turns the API's stable error codes into something a person can act on. */
export function bookingError(err: unknown, fallback = "Something went wrong. Please try again."): string {
  if (err instanceof ApiFetchError) {
    switch (err.code) {
      case "session_slot_taken": return "You already have an interview at that time. Pick another slot.";
      case "round_locked": return "Complete the earlier rounds first.";
      case "round_already_booked": return "That round is already booked.";
      case "round_already_completed": return "That round is already completed.";
      case "loop_not_active": return "This track is paused or finished.";
      case "session_slot_in_past": return "That slot is in the past.";
      case "session_not_reschedulable": return "This interview can no longer be moved.";
      case "interview_access_required": return "Ask an admin for interview access";
      case "session_not_cancellable": return "This interview can no longer be cancelled.";
    }
  }
  return limitError(err) ?? fallback;
}
