import { describe, expect, it, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { addDays, startOfToday } from "../slots";
import { SlotPicker } from "./SlotPicker";

describe("SlotPicker", () => {
  it("offers hourly slots from 07:00 to 23:00", () => {
    render(<SlotPicker day={addDays(startOfToday(), 3)} hour={null} onChange={vi.fn()} sessions={[]} />);
    const times = within(screen.getByRole("group", { name: "Time" })).getAllByRole("button");
    expect(times).toHaveLength(17);
    expect(times[0]).toHaveTextContent("07:00");
    expect(times[times.length - 1]).toHaveTextContent("23:00");
    for (const t of times) expect(t).toBeEnabled();
  });

  it("picks an early or a late slot", async () => {
    const onChange = vi.fn();
    const day = addDays(startOfToday(), 3);
    render(<SlotPicker day={day} hour={null} onChange={onChange} sessions={[]} />);
    await userEvent.click(screen.getByRole("button", { name: "07:00" }));
    await userEvent.click(screen.getByRole("button", { name: "23:00" }));
    expect(onChange).toHaveBeenNthCalledWith(1, day, 7);
    expect(onChange).toHaveBeenNthCalledWith(2, day, 23);
  });
});
