import { afterEach, beforeEach, describe, it, expect, vi } from "vitest";
import { render, screen, act } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MockLiveSession } from "@/features/interview-live/session/MockLiveSession";

// LiveInterviewInner reads useRouter() unconditionally (for the `error` state's recovery
// button) — stub it since these tests never leave the app-router-less test environment.
// The readiness poll needs a QueryClient; these tests never read its answer.
vi.mock("@/features/interview-live/session/useInterviewerReadiness", () => ({ useInterviewerReadiness: () => true }));
vi.mock("next/navigation", async () => {
  const actual = await vi.importActual<typeof import("next/navigation")>("next/navigation");
  return { ...actual, useRouter: () => ({ push: vi.fn() }) };
});
// LiveInterview now gates on the server session status (Task 5) before mounting the provider —
// these tests exercise the prejoin view, so report a PREP_READY session as already loaded.
vi.mock("@/features/interview/hooks", () => ({
  useLiveState: () => ({ data: { status: "PREP_READY" }, isLoading: false }),
  useSession: () => ({ data: { liveAvailable: true }, isLoading: false }),
}));
// The instructions page now gets the interviewer ready on mount: keep the network out of these tests.
vi.mock("@/features/interview/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/interview/api")>()),
  warmLive: vi.fn(async () => ({ warming: false })),
}));

import LiveInterview from "./LiveInterview";

// PrejoinView's camera preview acquires its stream via a real (mocked) getUserMedia() call, which
// resolves asynchronously. Flushing a macrotask after render lets that settle inside act() so it
// doesn't leak an "update not wrapped in act" warning into whichever test runs next.
async function flushMicrotasks() {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

describe("LiveInterview / PrejoinView", () => {
  // The instruction page is only shown full screen (FullscreenGate), so these tests start from there.
  beforeEach(() => {
    (document as unknown as { fullscreenElement: Element | null }).fullscreenElement = document.documentElement;
  });
  afterEach(() => {
    (document as unknown as { fullscreenElement: Element | null }).fullscreenElement = null;
  });

  it("shows the prejoin content with dos/don'ts, the AI-interviewer notice, a T&C checkbox, and a camera preview", async () => {
    render(<LiveInterview sessionId="s1" session={new MockLiveSession()} />);

    expect(screen.getByText(/AI interviewer/i)).toBeInTheDocument();
    expect(screen.getAllByText(/full screen/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/quiet, well-lit space/i)).toBeInTheDocument();
    expect(
      screen.getByRole("checkbox", { name: /agree to the rules/i }),
    ).toBeInTheDocument();
    expect(document.querySelector("video")).toBeInTheDocument();

    await flushMicrotasks();
  });

  it("tells the candidate the interviewer sees their cursor, typing and drawing", async () => {
    render(<LiveInterview sessionId="s1" session={new MockLiveSession()} />);
    expect(
      // The paragraph goes on (what the interviewer notices about typing): match its opening sentences.
      screen.getByText(/^While you work, the interviewer sees your cursor, what you type and draw, and what you say as you do it\. Your answers and code are saved for your debrief; your cursor and keystroke trail are not, only short summaries of them\./),
    ).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: /that the interviewer sees my cursor, typing and drawing/i })).toBeInTheDocument();
    await flushMicrotasks();
  });

  it("shows the camera preview mirrored, like a selfie view", async () => {
    render(<LiveInterview sessionId="s1" session={new MockLiveSession()} />);
    expect(document.querySelector("video")).toHaveClass("-scale-x-100");
    await flushMicrotasks();
  });

  it("disables Continue until the T&C checkbox is checked", async () => {
    const user = userEvent.setup();
    render(<LiveInterview sessionId="s1" session={new MockLiveSession()} />);

    const continueButton = screen.getByRole("button", { name: /continue/i });
    const checkbox = screen.getByRole("checkbox", {
      name: /agree to the rules/i,
    });

    expect(continueButton).toBeDisabled();

    await user.click(checkbox);

    expect(continueButton).toBeEnabled();

    await flushMicrotasks();
  });
});
