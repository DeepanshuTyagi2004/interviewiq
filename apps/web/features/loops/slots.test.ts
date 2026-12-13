import { describe, expect, it } from "vitest";
import { FIRST_SLOT_HOUR, hourLabel, isSlotTaken, LAST_SLOT_HOUR, SLOT_HOURS, slotAt } from "./slots";

describe("booking slots", () => {
  it("offers every hour from 07:00 to 23:00, local time", () => {
    expect(FIRST_SLOT_HOUR).toBe(7);
    expect(LAST_SLOT_HOUR).toBe(23);
    expect(SLOT_HOURS).toEqual([7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23]);
    expect(hourLabel(SLOT_HOURS[0])).toBe("07:00");
    expect(hourLabel(SLOT_HOURS[SLOT_HOURS.length - 1])).toBe("23:00");
  });

  it("keeps the last slot on the chosen day", () => {
    const day = new Date(2030, 0, 15);
    const last = slotAt(day, LAST_SLOT_HOUR);
    expect(last.getDate()).toBe(15);
    expect(last.getHours()).toBe(23);
  });

  it("treats a slot within an hour of another interview as taken, at the new early and late hours too", () => {
    const day = new Date(2030, 0, 15);
    const sessions = [
      { id: "a", status: "SCHEDULED" as const, scheduledAt: slotAt(day, 7).toISOString() },
      { id: "b", status: "CANCELLED" as const, scheduledAt: slotAt(day, 22).toISOString() },
    ];
    expect(isSlotTaken(slotAt(day, 7), sessions)).toBe(true);
    expect(isSlotTaken(slotAt(day, 8), sessions)).toBe(false);
    expect(isSlotTaken(slotAt(day, 22), sessions)).toBe(false);
    expect(isSlotTaken(slotAt(day, 7), sessions, "a")).toBe(false);
  });
});
