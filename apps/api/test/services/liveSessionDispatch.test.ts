import { describe, expect, it } from "vitest";
import { LiveKitTokenService, type AgentRooms } from "../../src/integrations/livekit.js";
import { LiveAvailability } from "../../src/services/liveAvailability.js";
import { LiveSessionService } from "../../src/services/liveSessions.js";

/**
 * The interviewer dispatch on its own: a fake room admin and a capturing logger, no database. Covers what the log says (which
 * caller, and why a dispatch was or was not made) and that the two presence checks run side by side, not one after the other.
 */

const ME = "u1";
const SID = "s1";

function build(rooms: Partial<AgentRooms> & { calls?: string[]; warmPerHour?: number } = {}) {
  const calls: string[] = rooms.calls ?? [];
  // The dispatch guard is stored on the session row: the fake keeps the same three columns the repository writes.
  const row = { id: SID, candidateId: ME, status: "PREP_READY", liveStartedAt: null, lastDispatchAt: null as Date | null };
  const warm = { count: 0, windowStart: null as Date | null };
  const sessions = {
    findByIdAndCandidateId: async (_id: string, candidate: string) => (candidate === ME ? row : null),
    findById: async () => row,
    transitionStatus: async () => ({ ...row, status: "LIVE_IN_PROGRESS" }),
    claimDispatch: async (_id: string, now: Date, debounceMs: number) => {
      const previous = row.lastDispatchAt;
      if (previous && now.getTime() - previous.getTime() < debounceMs) return null;
      row.lastDispatchAt = now;
      return { previous };
    },
    releaseDispatch: async (_id: string, _claimedAt: Date, previous: Date | null) => { row.lastDispatchAt = previous; },
    claimWarmDispatch: async (_id: string, now: Date, perHour: number) => {
      if (!warm.windowStart || now.getTime() - warm.windowStart.getTime() >= 3_600_000) { warm.windowStart = now; warm.count = 0; }
      if (warm.count >= perHour) return false;
      warm.count++;
      return true;
    },
  } as never;
  const fake: AgentRooms = {
    dispatchAgent: rooms.dispatchAgent ?? (async () => { calls.push("dispatch"); }),
    hasAgent: rooms.hasAgent ?? (async () => false),
    hasDispatch: rooms.hasDispatch ?? (async () => false),
  };
  const lines: string[] = [];
  const log = { info: (m: string) => lines.push(`info ${m}`), warn: (m: string) => lines.push(`warn ${m}`) } as never;
  const service = new LiveSessionService(
    sessions,
    new LiveKitTokenService("wss://x", "k", "secret-secret-secret-secret-secret-1"),
    { recordSeen: async () => {} } as never,
    new LiveAvailability(true),
    fake,
    null,
    log,
    null,
    null,
    { assertCanInterview: async () => {}, assertCanGoLive: async () => {} } as never,
    null,
    null,
    { warmDispatchesPerHour: rooms.warmPerHour ?? 6 },
  );
  return { service, lines, calls, row };
}
const interviewerLines = (lines: string[]) => lines.filter((l) => l.includes("interviewer for session"));

describe("the interviewer dispatch log", () => {
  it("says who asked, and that it dispatched because nobody was there", async () => {
    const { service, lines } = build();
    await service.warm(ME, SID);
    expect(interviewerLines(lines)).toEqual([`info interviewer for session ${SID} (warm): dispatched, none in the room`]);
  });

  it("says go-live asked, and why it did not dispatch: the interviewer is already in the room", async () => {
    const { service, lines } = build({ hasAgent: async () => true });
    await service.startLive(ME, SID);
    expect(interviewerLines(lines)).toEqual([`info interviewer for session ${SID} (go-live): skipped, interviewer in the room`]);
  });

  it("says skipped because a dispatch is pending, and because one went out under 30 seconds ago", async () => {
    const pending = build({ hasDispatch: async () => true });
    await pending.service.warm(ME, SID);
    expect(interviewerLines(pending.lines)).toEqual([`info interviewer for session ${SID} (warm): skipped, interviewer dispatch pending`]);

    const recent = build();
    await recent.service.warm(ME, SID); // dispatches
    await recent.service.startLive(ME, SID); // the warm-up dispatched a moment ago
    expect(interviewerLines(recent.lines)).toEqual([
      `info interviewer for session ${SID} (warm): dispatched, none in the room`,
      `info interviewer for session ${SID} (go-live): skipped, dispatched under 30 s ago`,
    ]);
  });

  it("says when LiveKit refused the dispatch", async () => {
    const { service, lines } = build({ dispatchAgent: async () => { throw new Error("500"); } });
    await service.warm(ME, SID);
    expect(interviewerLines(lines)).toContain(`info interviewer for session ${SID} (warm): failed, LiveKit refused the dispatch`);
  });
});

describe("the stored dispatch guard", () => {
  it("a refused dispatch gives the 30 s claim back, so the next attempt is not skipped as recent", async () => {
    let refuse = true;
    const calls: string[] = [];
    const { service, row } = build({ calls, dispatchAgent: async () => { if (refuse) throw new Error("500"); calls.push("dispatch"); } });
    expect(await service.warm(ME, SID)).toEqual({ warming: false });
    expect(row.lastDispatchAt).toBeNull();
    refuse = false;
    expect(await service.warm(ME, SID)).toEqual({ warming: true });
    expect(calls).toEqual(["dispatch"]);
  });

  it("a dispatch another API instance made under 30 s ago is seen through the session row", async () => {
    const { service, calls, lines, row } = build();
    row.lastDispatchAt = new Date(Date.now() - 5_000); // written by another replica, or before a restart
    expect(await service.warm(ME, SID)).toEqual({ warming: true });
    expect(calls).toEqual([]);
    expect(interviewerLines(lines)).toEqual([`info interviewer for session ${SID} (warm): skipped, dispatched under 30 s ago`]);
  });

  it("warm-ups are held to the hourly limit per session, and say so in the log", async () => {
    const { service, calls, lines, row } = build({ warmPerHour: 2 });
    for (let i = 0; i < 3; i++) {
      row.lastDispatchAt = null; // the 30 s guard has passed and the interviewer never joined
      await service.warm(ME, SID);
    }
    expect(calls).toEqual(["dispatch", "dispatch"]);
    expect(interviewerLines(lines).at(-1)).toBe(`info interviewer for session ${SID} (warm): limited, warm-up limit reached (2 per hour)`);
    expect(await service.warm(ME, SID)).toEqual({ warming: false });
  });

  it("go-live is never held by the warm-up limit", async () => {
    const { service, calls, row } = build({ warmPerHour: 1 });
    await service.warm(ME, SID);
    row.lastDispatchAt = null;
    await service.warm(ME, SID); // limited
    await service.startLive(ME, SID);
    expect(calls).toEqual(["dispatch", "dispatch"]);
  });
});

describe("the presence checks before a dispatch", () => {
  it("run side by side, not one after the other", async () => {
    let inFlight = 0;
    let most = 0;
    const slow = (answer: boolean) => async () => {
      inFlight++;
      most = Math.max(most, inFlight);
      await new Promise((resolve) => setTimeout(resolve, 20));
      inFlight--;
      return answer;
    };
    const { service } = build({ hasAgent: slow(false), hasDispatch: slow(false) });
    await service.warm(ME, SID);
    expect(most).toBe(2);
  });

  it("a failed check does not hide a positive one: the interviewer is not dispatched twice", async () => {
    const { service, calls, lines } = build({ hasAgent: async () => { throw new Error("500"); }, hasDispatch: async () => true });
    expect(await service.warm(ME, SID)).toEqual({ warming: true });
    expect(calls).toEqual([]); // no dispatch
    expect(lines.filter((l) => l.startsWith("warn"))).toHaveLength(1);
  });

  it("two failed checks still dispatch, with one warning that names both", async () => {
    const { service, calls, lines } = build({
      hasAgent: async () => { throw new Error("a"); },
      hasDispatch: async () => { throw new Error("b"); },
    });
    expect(await service.warm(ME, SID)).toEqual({ warming: true });
    expect(calls).toEqual(["dispatch"]);
    expect(lines.filter((l) => l.startsWith("warn"))).toHaveLength(1);
  });
});

describe("the live context's preferences", () => {
  const liveRow = {
    id: SID, candidateId: ME, status: "LIVE_IN_PROGRESS", company: "google", role: "software-engineer", level: "sde1", roundType: "dsa",
    prepBriefing: null, roundMinutes: 30,
  };
  function contextService(preferences: { get(userId: string): Promise<unknown> } | null) {
    const lines: string[] = [];
    const service = new LiveSessionService(
      { findById: async () => liveRow } as never,
      new LiveKitTokenService("wss://x", "k", "secret-secret-secret-secret-secret-1"),
      { liveContext: async () => ({ firstName: "Asha", profile: { headline: null, skills: [], projects: [] } }) } as never,
      new LiveAvailability(true),
      null,
      null,
      { info: () => {}, warn: (m: string) => lines.push(m) } as never,
      null,
      null,
      { assertCanInterview: async () => {}, assertCanGoLive: async () => {} } as never,
      null,
      preferences as never,
    );
    return { service, lines };
  }

  it("carries language, voice and pace from the candidate's settings, and nothing else from them", async () => {
    const asked: string[] = [];
    const { service } = contextService({
      get: async (userId) => {
        asked.push(userId);
        return { interview: { language: "hinglish", voice: "warm", pace: "slower", captions: false, showTimer: true, deviceCheck: true, reminderLead: "1h" } };
      },
    });
    const context = await service.context(SID);
    expect(asked).toEqual([ME]);
    expect(context.preferences).toEqual({ language: "hinglish", voice: "warm", pace: "slower" });
    expect(context.round.duration_mins).toBe(30);
  });

  it("falls back to the defaults when the settings cannot be read, or no settings store is wired: a round is never stopped by it", async () => {
    const broken = contextService({ get: async () => { throw new Error("mongo down"); } });
    expect((await broken.service.context(SID)).preferences).toEqual({ language: "en", voice: "neutral", pace: "normal" });
    expect(broken.lines).toHaveLength(1);
    expect((await contextService(null).service.context(SID)).preferences).toEqual({ language: "en", voice: "neutral", pace: "normal" });
  });
});
