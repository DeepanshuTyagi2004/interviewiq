import { describe, expect, it } from "vitest";
import { ApiFetchError } from "@/lib/api-client/errors";
import { bookingError, limitError } from "./errors";

describe("bookingError", () => {
  it("maps interview_access_required to the access message", () => {
    const err = new ApiFetchError(403, "interview_access_required", "Interview access has not been granted to your account yet. Ask an admin.");
    expect(bookingError(err)).toBe("Ask an admin for interview access");
  });

  it("says when a round in its cooldown can be booked again", () => {
    const err = new ApiFetchError(409, "round_cooldown", "you can retake this round after 2026-10-25");
    const text = bookingError(err);
    expect(text).toMatch(/^This round is in its retake cooldown\. You can book it again after /);
    expect(text).toMatch(/25/);
  });

  it("keeps a cooldown message useful when the date cannot be read", () => {
    expect(bookingError(new ApiFetchError(409, "round_cooldown", "cooldown"))).toBe(
      "This round is in its retake cooldown. Its report shows when you can book it again.",
    );
  });

  it("explains the cap on open bookings and the used-up trial", () => {
    expect(bookingError(new ApiFetchError(409, "open_bookings_limit", "x"))).toBe(
      "You have reached the limit of booked interviews that have not started. Take or cancel one, then book again.",
    );
    expect(bookingError(new ApiFetchError(403, "trial_rounds_used", "x"))).toBe(
      "You have used your free practice rounds. Ask an admin for interview access to book more.",
    );
  });

  it("explains a rate limit instead of the generic fallback", () => {
    expect(bookingError(new ApiFetchError(429, "rate_limited", "x"), "Couldn't book.")).toBe("Too many attempts. Wait a few minutes and try again.");
  });

  it("falls back for an unknown code or a non-API error", () => {
    expect(bookingError(new ApiFetchError(500, "boom", "x"), "Couldn't book.")).toBe("Couldn't book.");
    expect(bookingError(new Error("offline"))).toBe("Something went wrong. Please try again.");
  });
});

describe("limitError", () => {
  it("says when the next live round can start", () => {
    const text = limitError(new ApiFetchError(429, "live_rounds_limit", "You have started 5 live rounds in the last 24 hours. You can start the next one after 2026-10-25T09:30Z."));
    expect(text).toMatch(/^You have reached the limit of live rounds in 24 hours\. You can start the next one after /);
  });

  it("still explains the live limit without a time", () => {
    expect(limitError(new ApiFetchError(429, "live_rounds_limit", "limit"))).toBe("You have reached the limit of live rounds in 24 hours. Try again later.");
  });

  it("is null for anything that is not a limit", () => {
    expect(limitError(new ApiFetchError(409, "session_slot_taken", "x"))).toBeNull();
    expect(limitError(new Error("offline"))).toBeNull();
  });
});
