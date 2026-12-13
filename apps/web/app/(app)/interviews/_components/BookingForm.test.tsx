import { afterEach, describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { selectOption } from "@/tests/helpers/select-option";
import type { JdSummary } from "@/features/jobs";
import type { CreateInterviewSessionRequest } from "@/features/interview";

// Use vi.hoisted so the mocks are available when vi.mock factories run.
const { mutateMock, toastSuccess, toastError } = vi.hoisted(() => ({
  mutateMock: vi.fn(),
  toastSuccess: vi.fn(),
  toastError: vi.fn(),
}));

const SAMPLE_JDS: JdSummary[] = [
  {
    id: "jd-1",
    company: "google",
    companyName: "Google",
    role: "Software Engineer",
    level: "sde2",
    title: "Software Engineer",
    specialization: "Backend",
    dataConfidence: null,
    dataAvailability: "rich",
  },
];

// Mock the jobs hook so the role picker has a deterministic option to pick.
vi.mock("@/features/jobs", () => ({
  useJds: () => ({ data: SAMPLE_JDS, isLoading: false }),
}));

// No tracks: the role list keeps its catalogue order.
vi.mock("@/features/loops", () => ({
  useLoops: () => ({ data: [], isLoading: false }),
}));

// Mock the interview hook: capture mutate so we can assert the request body it was called with.
vi.mock("@/features/interview", () => ({
  useCreateSession: () => ({ mutate: mutateMock, isPending: false }),
}));

// Mock sonner so the success/error toast calls don't require a real Toaster.
vi.mock("sonner", () => ({
  toast: { success: toastSuccess, error: toastError },
}));

import { BookingForm } from "./BookingForm";

// The viewer may book and join in these tests.
const access = vi.hoisted(() => ({ trialRoundsLeft: null as number | null }));
vi.mock("@/lib/hooks/useCurrentUser", () => ({ useCurrentUser: () => ({ canInterview: true, interviewBlocked: false, trialRoundsLeft: access.trialRoundsLeft }) }));

describe("BookingForm", () => {
  beforeEach(() => {
    mutateMock.mockClear();
    toastSuccess.mockClear();
    toastError.mockClear();
  });

  it("renders a mode toggle with Start now and Schedule for later options", () => {
    render(<BookingForm />);

    expect(screen.getByRole("radio", { name: /start now/i })).toBeInTheDocument();
    expect(
      screen.getByRole("radio", { name: /schedule for later/i }),
    ).toBeInTheDocument();
  });

  it("calls create.mutate with a near-now scheduledAt and a timezone on Start now", async () => {
    const user = userEvent.setup();
    render(<BookingForm />);

    // "now" is the default mode — no need to toggle it explicitly.
    await selectOption(
      screen.getByRole("combobox", { name: /job description/i }),
      "Google · Software Engineer (SDE II)", user,
    );
    await user.click(screen.getByRole("button", { name: /^start now$/i }));

    expect(mutateMock).toHaveBeenCalledTimes(1);
    const body = mutateMock.mock.calls[0]![0] as CreateInterviewSessionRequest;

    expect(body.jobDescriptionId).toBe("jd-1");
    expect(body.roundType).toBeUndefined();
    expect(typeof body.timezone).toBe("string");
    expect(body.timezone.length).toBeGreaterThan(0);

    const scheduledAtMs = new Date(body.scheduledAt).getTime();
    const deltaMs = scheduledAtMs - Date.now();
    expect(deltaMs).toBeGreaterThan(0);
    expect(deltaMs).toBeLessThan(2 * 60_000);
  });

  it("offers hourly slots from 07:00 to 23:00 when scheduling", async () => {
    const user = userEvent.setup();
    render(<BookingForm />);
    await user.click(screen.getByRole("radio", { name: /schedule for later/i }));
    const times = within(screen.getByRole("group", { name: /^Time/ })).getAllByRole("button");
    expect(times).toHaveLength(17);
    expect(times[0]).toHaveTextContent("07:00");
    expect(times[times.length - 1]).toHaveTextContent("23:00");
  });

  describe("self-serve trial", () => {
    afterEach(() => { access.trialRoundsLeft = null; });

    it("says nothing about free rounds to an account that is not on a trial", () => {
      render(<BookingForm initialJobDescriptionId="jd-1" />);
      expect(screen.queryByText(/free practice round/)).toBeNull();
    });

    it("shows the rounds left", () => {
      access.trialRoundsLeft = 1;
      render(<BookingForm initialJobDescriptionId="jd-1" />);
      expect(screen.getByText("You have 1 free practice round left.")).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /^start now$/i })).toBeEnabled();
    });

    it("stops a booking once the trial is used", () => {
      access.trialRoundsLeft = 0;
      render(<BookingForm initialJobDescriptionId="jd-1" />);
      expect(screen.getByText("You have used your free practice rounds. Ask an admin for interview access to book more.")).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /^start now$/i })).toBeDisabled();
    });
  });

  describe("roadmap prefill (?jd=&round=)", () => {
    it("pre-selects the JD and round and books that round", async () => {
      const user = userEvent.setup();
      render(<BookingForm initialJobDescriptionId="jd-1" initialRoundType="system-design" />);

      expect(screen.getByRole("combobox", { name: /job description/i })).toHaveTextContent("Google · Software Engineer (SDE II)");
      expect(screen.getByRole("button", { name: "System Design" })).toHaveAttribute("aria-pressed", "true");

      await user.click(screen.getByRole("button", { name: /^start now$/i }));

      const body = mutateMock.mock.calls[0]![0] as CreateInterviewSessionRequest;
      expect(body.jobDescriptionId).toBe("jd-1");
      expect(body.roundType).toBe("system-design");
    });

    it("ignores a JD that isn't in the role list", () => {
      render(<BookingForm initialJobDescriptionId="jd-not-mine" />);

      expect(screen.getByRole("combobox", { name: /job description/i })).toHaveTextContent("Select a role");
      expect(screen.getByRole("button", { name: /^start now$/i })).toBeDisabled();
      // No round chip starts out selected either.
      expect(screen.queryAllByRole("button", { pressed: true })).toHaveLength(0);
    });

    it("lets the candidate clear a pre-selected round, leaving it to the backend", async () => {
      const user = userEvent.setup();
      render(<BookingForm initialJobDescriptionId="jd-1" initialRoundType="lld" />);

      const chip = screen.getByRole("button", { name: "Low-Level Design" });
      await user.click(chip);
      expect(chip).toHaveAttribute("aria-pressed", "false");

      await user.click(screen.getByRole("button", { name: /^start now$/i }));
      const body = mutateMock.mock.calls[0]![0] as CreateInterviewSessionRequest;
      expect(body.roundType).toBeUndefined();
    });
  });
});
