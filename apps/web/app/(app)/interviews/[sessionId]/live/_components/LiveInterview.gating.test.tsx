import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";

const push = vi.fn();
// The readiness poll needs a QueryClient; these tests never read its answer.
vi.mock("@/features/interview-live/session/useInterviewerReadiness", () => ({ useInterviewerReadiness: () => true }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
const useLiveState = vi.fn();
const useSessionInfo = vi.fn(() => ({ data: { liveAvailable: true }, isLoading: false }));
vi.mock("@/features/interview/hooks", () => ({
  useLiveState: (id: string) => useLiveState(id),
  useSession: () => useSessionInfo(),
}));
// The instructions page now gets the interviewer ready on mount: keep the network out of these tests.
vi.mock("@/features/interview/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/interview/api")>()),
  warmLive: vi.fn(async () => ({ warming: false })),
}));
// keep the provider real but with an injected inert session
import type { LiveSession } from "@/features/interview-live/session/types";
const inert: Partial<LiveSession> = {
  connectionState: "idle", getLocalStream: () => null, setMicEnabled() {}, setCameraEnabled() {},
  send: () => "m1", sendBytes: async () => {}, onMessage: () => () => {}, onBoardRestore: () => () => {},
  onTranscript: () => () => {}, onAgentState: () => () => {}, onConnectionChange: () => () => {},
  connect: async () => {}, disconnect: async () => {},
};

import LiveInterview from "./LiveInterview";

describe("live route gating", () => {
  // vitest.config.ts doesn't set clearMocks — reset the shared `push`/`useLiveState` mocks
  // ourselves so call history from one test doesn't leak into the next.
  beforeEach(() => {
    push.mockClear();
    useLiveState.mockReset();
    useSessionInfo.mockReturnValue({ data: { liveAvailable: true }, isLoading: false });
  });

  it("keeps a ready session out of the room while the live interviewer is unavailable", () => {
    useLiveState.mockReturnValue({ data: { status: "PREP_READY" }, isLoading: false });
    useSessionInfo.mockReturnValue({ data: { liveAvailable: false }, isLoading: false });
    render(<LiveInterview sessionId="s1" session={inert as LiveSession} />);
    expect(screen.getByText(/Live sessions open soon/)).toBeInTheDocument();
  });

  it("routes to the report for a COMPLETED session", () => {
    useLiveState.mockReturnValue({ data: { status: "COMPLETED" }, isLoading: false });
    render(<LiveInterview sessionId="s1" session={inert as LiveSession} />);
    expect(push).toHaveBeenCalledWith("/interviews/s1/report");
  });

  it("shows prejoin for a PREP_READY session", () => {
    useLiveState.mockReturnValue({ data: { status: "PREP_READY" }, isLoading: false });
    render(<LiveInterview sessionId="s1" session={inert as LiveSession} />);
    expect(screen.queryByText(/report/i)).toBeNull();
    expect(push).not.toHaveBeenCalled();
  });

  it("shows a fetch-error affordance (not an infinite spinner) when getLive errors, and never mounts the provider", () => {
    useLiveState.mockReturnValue({ data: undefined, isLoading: false, isError: true });
    render(<LiveInterview sessionId="s1" session={inert as LiveSession} />);

    const backButton = screen.getByRole("button", { name: /back to interviews/i });
    expect(backButton).toBeInTheDocument();

    // If LiveSessionProvider had mounted, its machine starts at `prejoin`, which renders this
    // T&C checkbox copy — its absence is proof the provider (and its connection-change wiring)
    // never mounted for an unenterable, errored gate.
    expect(screen.queryByText(/agree to the rules/i)).toBeNull();
  });
});
