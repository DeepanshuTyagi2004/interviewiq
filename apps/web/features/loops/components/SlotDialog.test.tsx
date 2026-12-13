import { afterEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { newRoundNode } from "../graph";
import type { Loop } from "../types";
import { BookRoundDialog } from "./SlotDialog";

// The viewer may book and join in these tests.
const mocks = vi.hoisted(() => ({ book: vi.fn(), trialRoundsLeft: null as number | null }));
vi.mock("@/lib/hooks/useCurrentUser", () => ({ useCurrentUser: () => ({ canInterview: true, interviewBlocked: false, trialRoundsLeft: mocks.trialRoundsLeft }) }));

vi.mock("@/features/interview", () => ({ useCreateSession: () => ({ mutate: mocks.book }), useMySessions: () => ({ data: { sessions: [] } }) }));
vi.mock("./SlotPicker", () => ({ SlotPicker: () => null }));

describe("standalone round booking", () => {
  it("books by loop and node without manufacturing a job description", async () => {
    const node = newRoundNode("dsa", { x: 0, y: 0 });
    const loop: Loop = { id: "l-1", name: "SQL practice", level: "staff", jdId: null, jd: null, processId: "p-1", kind: "standalone", status: "active", countsTowardReadiness: false, readiness: null, confirmedAt: "2030-01-01", graph: { nodes: [node], edges: [] }, progress: { total: 1, completed: 0, nextNodeIds: [node.id] }, nodeStates: { [node.id]: "available" }, nodeResults: {}, sessions: [] };
    const user = userEvent.setup();
    render(<BookRoundDialog loop={loop} nodeId={node.id} onOpenChange={vi.fn()} />);
    expect(screen.getByRole("dialog")).toHaveAccessibleDescription(/SQL practice · Staff/);
    await user.click(screen.getByRole("button", { name: "Start now" }));
    expect(mocks.book.mock.calls[0][0]).toMatchObject({ loopId: "l-1", nodeId: node.id, scheduledAt: expect.any(String), timezone: expect.any(String) });
    expect(mocks.book.mock.calls[0][0]).not.toHaveProperty("jobDescriptionId");
  });

  it("describes the round as 30-45 min before it is booked, even if the saved node still holds 60", () => {
    const node = { ...newRoundNode("dsa", { x: 0, y: 0 }), durationMinutes: 60 };
    const loop: Loop = { id: "l-2", name: "Old loop", level: "sde2", jdId: null, jd: null, processId: null, kind: "standalone", status: "active", countsTowardReadiness: false, readiness: null, confirmedAt: "2030-01-01", graph: { nodes: [node], edges: [] }, progress: { total: 1, completed: 0, nextNodeIds: [node.id] }, nodeStates: { [node.id]: "available" }, nodeResults: {}, sessions: [] };
    render(<BookRoundDialog loop={loop} nodeId={node.id} onOpenChange={vi.fn()} />);
    expect(screen.getByRole("dialog")).toHaveAccessibleDescription(/ · 30-45 min$/);
  });
});

describe("self-serve trial in the booking dialog", () => {
  afterEach(() => { mocks.trialRoundsLeft = null; mocks.book.mockClear(); });
  const node = newRoundNode("dsa", { x: 0, y: 0 });
  const loop: Loop = { id: "l-3", name: "Trial loop", level: "sde1", jdId: null, jd: null, processId: null, kind: "standalone", status: "active", countsTowardReadiness: false, readiness: null, confirmedAt: "2030-01-01", graph: { nodes: [node], edges: [] }, progress: { total: 1, completed: 0, nextNodeIds: [node.id] }, nodeStates: { [node.id]: "available" }, nodeResults: {}, sessions: [] };

  it("says nothing about free rounds to an account that is not on a trial", () => {
    render(<BookRoundDialog loop={loop} nodeId={node.id} onOpenChange={vi.fn()} />);
    expect(screen.queryByText(/free practice round/)).toBeNull();
    expect(screen.getByRole("button", { name: "Start now" })).toBeEnabled();
  });

  it("shows the rounds left on the trial", () => {
    mocks.trialRoundsLeft = 2;
    render(<BookRoundDialog loop={loop} nodeId={node.id} onOpenChange={vi.fn()} />);
    expect(screen.getByText("You have 2 free practice rounds left.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Start now" })).toBeEnabled();
  });

  it("stops a booking once the trial is used, and says what to do", async () => {
    mocks.trialRoundsLeft = 0;
    render(<BookRoundDialog loop={loop} nodeId={node.id} onOpenChange={vi.fn()} />);
    expect(screen.getByText("You have used your free practice rounds. Ask an admin for interview access to book more.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Start now" })).toBeDisabled();
    expect(mocks.book).not.toHaveBeenCalled();
  });
});
