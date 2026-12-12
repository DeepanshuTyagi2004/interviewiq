import { randomUUID } from "node:crypto";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import type { Database } from "../../src/db/pg/client.js";
import type { InterviewSessionRow, JobDescriptionRow, UserRow } from "../../src/db/pg/schema.js";
import type { Role } from "../../src/domain/enums.js";
import { ApiError } from "../../src/lib/errors.js";
import {
  CompanyRepository, CompanyRoleConfigRepository, InterviewSessionRepository, JobDescriptionRepository, LoopRepository, UserRepository,
} from "../../src/repositories/pg.js";
import { InterviewAccess, type InterviewLimits } from "../../src/services/interviewAccess.js";
import { InterviewSessionService, type CreateSessionRequest } from "../../src/services/interviewSessions.js";
import { LiveAvailability } from "../../src/services/liveAvailability.js";
import { createTestDb, testConfig } from "../support/harness.js";

/**
 * Usage limits, the self-serve trial, the retake cooldown on plain bookings and the stored dispatch guard, against
 * Postgres (PGlite) only: no Mongo, prep stubbed. The route-level versions of these live in the route suites.
 */

let db: Database;
let close: () => Promise<void>;
let users: UserRepository;
let sessions: InterviewSessionRepository;
let jds: JobDescriptionRepository;
let jd: JobDescriptionRow;

const DAY = 864e5;
const NO_LIMITS: InterviewLimits = { selfServeTrialRounds: 0, liveRoundsPerDay: 0, openBookings: 0 };

beforeAll(async () => {
  ({ db, close } = await createTestDb());
  users = new UserRepository(db);
  sessions = new InterviewSessionRepository(db);
  jds = new JobDescriptionRepository(db);
  await new CompanyRepository(db).insert({ name: "Google", slug: "google", tier: 2, publishedAt: new Date() });
  await new CompanyRoleConfigRepository(db).insert({ company: "google", role: "software-engineer", level: "sde1", enabled: true });
  jd = await jds.insert({
    company: "google", role: "software-engineer", level: "sde1", title: "SDE 1", specialization: "backend", description: "Build things",
    techStack: "Java", sourceUrl: null, source: "seed", active: true,
  });
});
afterAll(() => close());

let seq = 0;
async function user(role: Role = "CANDIDATE"): Promise<UserRow> {
  seq++;
  const u = await users.upsertByGoogleSub({ googleSub: `sub-${seq}-${randomUUID()}`, email: `u${seq}-${randomUUID().slice(0, 8)}@example.com`, name: `User ${seq}`, promoteToAdmin: role === "ADMIN" });
  return role === "CANDIDATE" ? (await users.updateRole(u.id, "CANDIDATE"))! : u;
}

let slot = 0;
/** A fresh future slot each call, two hours apart, so the slot check never interferes. */
const nextSlot = () => new Date(Date.now() + 30 * DAY + ++slot * 2 * 3_600_000);

function seed(candidateId: string, overrides: Partial<Parameters<InterviewSessionRepository["insert"]>[0]> = {}): Promise<InterviewSessionRow> {
  return sessions.insert({
    candidateId, jobDescriptionId: jd.id, company: jd.company, role: jd.role, level: jd.level, specialization: jd.specialization,
    roundType: "dsa", scheduledAt: nextSlot(), timezone: "Asia/Kolkata", status: "SCHEDULED", ...overrides,
  });
}

function build(limits: Partial<InterviewLimits> = {}, options = { plainBookingCooldown: true }) {
  const access = new InterviewAccess(users, sessions, { ...NO_LIMITS, ...limits });
  const prep = { onBooked: async (s: InterviewSessionRow) => s, onCancelled: async () => {} } as never;
  const service = new InterviewSessionService(
    sessions, jds, new CompanyRoleConfigRepository(db), new CompanyRepository(db), prep, access, undefined, new LoopRepository(db),
    new LiveAvailability(true), options,
  );
  return { access, service };
}

const request = (over: Partial<CreateSessionRequest> = {}): CreateSessionRequest => ({
  jobDescriptionId: jd.id, roundType: "dsa", scheduledAt: nextSlot(), timezone: "Asia/Kolkata", loopId: null, nodeId: null, ...over,
});

async function refused(p: Promise<unknown>, status: number, code: string): Promise<ApiError> {
  const err = await p.then(() => null, (e: unknown) => e);
  expect(err).toBeInstanceOf(ApiError);
  expect(err).toMatchObject({ status, code });
  return err as ApiError;
}

describe("the settings", () => {
  // The harness switches the caps off for the other suites; these are the shipped defaults, each set back by name.
  const shipped = { LIVE_ROUNDS_PER_DAY_CAP: undefined, OPEN_BOOKINGS_CAP: undefined, WARM_DISPATCHES_PER_HOUR: undefined } as unknown as Record<string, string>;

  it("default to: cooldown on plain bookings on, 5 live rounds a day, 5 open bookings, no self-serve trial, 6 warm-ups an hour", () => {
    expect(testConfig(shipped).interviews).toEqual({
      plainBookingCooldown: true, liveRoundsPerDay: 5, openBookings: 5, selfServeTrialRounds: 0, warmDispatchesPerHour: 6,
    });
  });

  it("read each one from its environment variable", () => {
    const config = testConfig({
      PLAIN_BOOKING_COOLDOWN_ENFORCED: "false", LIVE_ROUNDS_PER_DAY_CAP: "0", OPEN_BOOKINGS_CAP: "9", SELF_SERVE_TRIAL_ROUNDS: "2", WARM_DISPATCHES_PER_HOUR: "0",
    });
    // A warm-up limit of 0 would stop every warm-up, so the floor is 1.
    expect(config.interviews).toEqual({ plainBookingCooldown: false, liveRoundsPerDay: 0, openBookings: 9, selfServeTrialRounds: 2, warmDispatchesPerHour: 1 });
  });
});

describe("migration 0013", () => {
  it("adds the dispatch guard columns with safe defaults", async () => {
    const s = await seed((await user()).id);
    expect(s).toMatchObject({ lastDispatchAt: null, warmDispatchCount: 0, warmDispatchWindowStart: null });
  });
});

describe("the retake cooldown on a plain booking", () => {
  it("refuses a plain booking of the same JD and round type while a round is cooling down", async () => {
    const u = await user();
    const until = new Date(Date.now() + 5 * DAY);
    await seed(u.id, { status: "COMPLETED", loopId: null, retakeAfter: until, scheduledAt: new Date(Date.now() - DAY) });
    const err = await refused(build().service.createSession(u.id, request()), 409, "round_cooldown");
    expect(err.message).toBe(`you can retake this round after ${until.toISOString().slice(0, 10)}`);
  });

  it("lets another round type of that JD, a past cooldown, and another candidate through", async () => {
    const u = await user();
    await seed(u.id, { status: "COMPLETED", retakeAfter: new Date(Date.now() + 5 * DAY), scheduledAt: new Date(Date.now() - DAY) });
    const { service } = build();
    expect((await service.createSession(u.id, request({ roundType: "behavioural" }))).roundType).toBe("behavioural");

    const past = await user();
    await seed(past.id, { status: "COMPLETED", retakeAfter: new Date(Date.now() - 60_000), scheduledAt: new Date(Date.now() - 8 * DAY) });
    expect((await service.createSession(past.id, request())).status).toBe("SCHEDULED");

    expect((await service.createSession((await user()).id, request())).status).toBe("SCHEDULED");
  });

  it("is a setting: with PLAIN_BOOKING_COOLDOWN_ENFORCED off the booking goes through as before", async () => {
    const u = await user();
    await seed(u.id, { status: "COMPLETED", retakeAfter: new Date(Date.now() + 5 * DAY), scheduledAt: new Date(Date.now() - DAY) });
    const { service } = build({}, { plainBookingCooldown: false });
    expect((await service.createSession(u.id, request())).status).toBe("SCHEDULED");
  });

  it("reports the latest retake date when two rounds are cooling down", async () => {
    const u = await user();
    const later = new Date(Date.now() + 9 * DAY);
    await seed(u.id, { status: "COMPLETED", retakeAfter: new Date(Date.now() + 2 * DAY), scheduledAt: new Date(Date.now() - 2 * DAY) });
    await seed(u.id, { status: "COMPLETED", retakeAfter: later, scheduledAt: new Date(Date.now() - DAY) });
    expect((await sessions.findRetakeAfter(u.id, jd.id, "dsa"))?.getTime()).toBe(later.getTime());
    expect(await sessions.findRetakeAfter(u.id, jd.id, "lld")).toBeNull();
  });
});

describe("the cap on open bookings", () => {
  it("refuses the booking over the cap with open_bookings_limit, and frees a place on cancel", async () => {
    const u = await user();
    const { service } = build({ openBookings: 2 });
    const first = await service.createSession(u.id, request());
    await service.createSession(u.id, request({ roundType: "behavioural" }));
    const err = await refused(service.createSession(u.id, request({ roundType: "lld" })), 409, "open_bookings_limit");
    expect(err.message).toBe("You already have 2 interviews booked that have not started. Take or cancel one before you book another.");
    await service.cancel(u.id, first.id);
    expect((await service.createSession(u.id, request({ roundType: "lld" }))).status).toBe("SCHEDULED");
  });

  it("counts only bookings that have not started, and forgets one whose slot passed over a day ago", async () => {
    const u = await user();
    await seed(u.id, { status: "COMPLETED", scheduledAt: new Date(Date.now() - 3 * DAY) });
    await seed(u.id, { status: "LIVE_IN_PROGRESS", scheduledAt: new Date(Date.now() - 600_000), liveStartedAt: new Date() });
    await seed(u.id, { status: "CANCELLED" });
    await seed(u.id, { status: "PREP_READY", scheduledAt: new Date(Date.now() - 2 * DAY) }); // never taken, slot long gone
    expect(await sessions.countOpenBookings(u.id)).toBe(0);
    await seed(u.id, { status: "PREP_FAILED" });
    await seed(u.id, { status: "PREP_READY", scheduledAt: new Date(Date.now() - 3_600_000) }); // "start now", an hour ago
    expect(await sessions.countOpenBookings(u.id)).toBe(2);
  });

  it("exempts an admin, and 0 switches the cap off", async () => {
    const admin = await user("ADMIN");
    const capped = build({ openBookings: 1 }).service;
    await capped.createSession(admin.id, request());
    expect((await capped.createSession(admin.id, request({ roundType: "lld" }))).status).toBe("SCHEDULED");

    const u = await user();
    const open = build({ openBookings: 0 }).service;
    for (const roundType of ["dsa", "lld", "behavioural"] as const) await open.createSession(u.id, request({ roundType }));
    expect(await sessions.countOpenBookings(u.id)).toBe(3);
  });

  it("holds under parallel bookings: the cap is checked inside the booking's lock", async () => {
    const u = await user();
    const { service } = build({ openBookings: 1 });
    const results = await Promise.allSettled([
      service.createSession(u.id, request()), service.createSession(u.id, request({ roundType: "lld" })),
    ]);
    expect(results.filter((r) => r.status === "fulfilled")).toHaveLength(1);
    expect(await sessions.countOpenBookings(u.id)).toBe(1);
  });
});

describe("the cap on live rounds in 24 hours", () => {
  it("lets a round start under the cap and refuses the one over it, naming when the next may start", async () => {
    const u = await user();
    const now = new Date("2030-03-10T12:00:00.000Z");
    const { access } = build({ liveRoundsPerDay: 2 });
    await seed(u.id, { status: "COMPLETED", liveStartedAt: new Date("2030-03-09T13:30:00.000Z") });
    await expect(access.assertCanGoLive(u.id, now)).resolves.toBeUndefined();
    await seed(u.id, { status: "COMPLETED", liveStartedAt: new Date("2030-03-10T09:00:00.000Z") });
    const err = await refused(access.assertCanGoLive(u.id, now), 429, "live_rounds_limit");
    expect(err.message).toBe("You have started 2 live rounds in the last 24 hours. You can start the next one after 2030-03-10T13:30Z.");
  });

  it("is a rolling window: a start more than 24 hours old no longer counts", async () => {
    const u = await user();
    const { access } = build({ liveRoundsPerDay: 1 });
    await seed(u.id, { status: "COMPLETED", liveStartedAt: new Date("2030-03-09T11:59:00.000Z") });
    await expect(access.assertCanGoLive(u.id, new Date("2030-03-10T12:00:00.000Z"))).resolves.toBeUndefined();
  });

  it("exempts an admin, and 0 switches the cap off", async () => {
    const now = new Date("2030-03-10T12:00:00.000Z");
    const admin = await user("ADMIN");
    await seed(admin.id, { status: "COMPLETED", liveStartedAt: new Date("2030-03-10T11:00:00.000Z") });
    await expect(build({ liveRoundsPerDay: 1 }).access.assertCanGoLive(admin.id, now)).resolves.toBeUndefined();

    const u = await user();
    await seed(u.id, { status: "COMPLETED", liveStartedAt: new Date("2030-03-10T11:00:00.000Z") });
    await expect(build({ liveRoundsPerDay: 0 }).access.assertCanGoLive(u.id, now)).resolves.toBeUndefined();
  });
});

describe("the self-serve trial", () => {
  it("is off at 0: a plain USER cannot book or act, exactly as before", async () => {
    const u = await user("USER");
    const { access, service } = build({ selfServeTrialRounds: 0 });
    await refused(access.assertCanInterview(u.id), 403, "interview_access_required");
    await refused(service.createSession(u.id, request()), 403, "interview_access_required");
    expect(await access.view(u)).toEqual({ canInterview: false, trialRoundsLeft: null });
  });

  it("lets a plain USER book that many rounds, then refuses with trial_rounds_used", async () => {
    const u = await user("USER");
    const { access, service } = build({ selfServeTrialRounds: 2 });
    expect(await access.view(u)).toEqual({ canInterview: true, trialRoundsLeft: 2 });
    await service.createSession(u.id, request());
    expect(await access.view(u)).toEqual({ canInterview: true, trialRoundsLeft: 1 });
    await service.createSession(u.id, request({ roundType: "behavioural" }));
    const err = await refused(service.createSession(u.id, request({ roundType: "lld" })), 403, "trial_rounds_used");
    expect(err.message).toBe("You have used your 2 free practice rounds. Ask an admin for interview access to book more.");
    // The rounds already booked stay usable: the user may still reschedule, warm and go live on them.
    await expect(access.assertCanInterview(u.id)).resolves.toBeUndefined();
    expect(await access.view(u)).toEqual({ canInterview: true, trialRoundsLeft: 0 });
  });

  it("gives a round back when a booking is cancelled before it started, but not once it went live", async () => {
    const u = await user("USER");
    const { access, service } = build({ selfServeTrialRounds: 1 });
    const booked = await service.createSession(u.id, request());
    await service.cancel(u.id, booked.id);
    expect((await access.view(u)).trialRoundsLeft).toBe(1);

    await seed(u.id, { status: "ABORTED_TECHNICAL", liveStartedAt: new Date(Date.now() - 3_600_000), scheduledAt: new Date(Date.now() - 3_700_000) });
    expect((await access.view(u)).trialRoundsLeft).toBe(0);
    await refused(service.createSession(u.id, request()), 403, "trial_rounds_used");
  });

  it("holds under parallel bookings", async () => {
    const u = await user("USER");
    const { service } = build({ selfServeTrialRounds: 1 });
    const results = await Promise.allSettled([
      service.createSession(u.id, request()), service.createSession(u.id, request({ roundType: "lld" })),
    ]);
    expect(results.filter((r) => r.status === "fulfilled")).toHaveLength(1);
    expect(await sessions.countTrialRoundsUsed(u.id)).toBe(1);
  });

  it("does not limit a CANDIDATE or an ADMIN, whose view carries no trial count", async () => {
    const c = await user();
    const { access, service } = build({ selfServeTrialRounds: 1 });
    await service.createSession(c.id, request());
    expect((await service.createSession(c.id, request({ roundType: "lld" }))).status).toBe("SCHEDULED");
    expect(await access.view(c)).toEqual({ canInterview: true, trialRoundsLeft: null });
    expect(await access.view(await user("ADMIN"))).toEqual({ canInterview: true, trialRoundsLeft: null });
  });

  it("a user past the trial (rounds taken while promoted, then demoted) cannot act", async () => {
    const u = await user("USER");
    for (let i = 0; i < 3; i++) await seed(u.id, { status: "COMPLETED", liveStartedAt: new Date(Date.now() - (i + 2) * DAY), scheduledAt: new Date(Date.now() - (i + 2) * DAY) });
    const { access } = build({ selfServeTrialRounds: 2 });
    expect(await access.view(u)).toEqual({ canInterview: false, trialRoundsLeft: 0 });
    await refused(access.assertCanInterview(u.id), 403, "interview_access_required");
  });
});

describe("the stored dispatch guard", () => {
  const T0 = new Date("2030-01-01T10:00:00.000Z");
  const at = (seconds: number) => new Date(T0.getTime() + seconds * 1000);

  it("claimDispatch takes the first claim, refuses a second inside the window and allows one after it", async () => {
    const s = await seed((await user()).id);
    expect(await sessions.claimDispatch(s.id, T0, 30_000)).toEqual({ previous: null });
    expect(await sessions.claimDispatch(s.id, at(10), 30_000)).toBeNull();
    expect((await sessions.findById(s.id))!.lastDispatchAt?.getTime()).toBe(T0.getTime());
    expect((await sessions.claimDispatch(s.id, at(31), 30_000))?.previous?.getTime()).toBe(T0.getTime());
  });

  it("only one of two parallel claims wins", async () => {
    const s = await seed((await user()).id);
    const claims = await Promise.all([sessions.claimDispatch(s.id, T0, 30_000), sessions.claimDispatch(s.id, at(1), 30_000)]);
    expect(claims.filter((c) => c !== null)).toHaveLength(1);
  });

  it("releaseDispatch gives a claim back, and leaves a newer claim alone", async () => {
    const s = await seed((await user()).id);
    const claim = (await sessions.claimDispatch(s.id, T0, 30_000))!;
    await sessions.releaseDispatch(s.id, T0, claim.previous);
    expect((await sessions.findById(s.id))!.lastDispatchAt).toBeNull();
    expect(await sessions.claimDispatch(s.id, at(1), 30_000)).not.toBeNull();
    await sessions.releaseDispatch(s.id, T0, null); // a stale release: the claim at T0+1 is someone else's
    expect((await sessions.findById(s.id))!.lastDispatchAt?.getTime()).toBe(at(1).getTime());
  });

  it("claimDispatch on an unknown session is refused", async () => {
    expect(await sessions.claimDispatch(randomUUID(), T0, 30_000)).toBeNull();
  });

  it("claimWarmDispatch allows the hour's count, refuses the next, and starts again when the hour has passed", async () => {
    const s = await seed((await user()).id);
    expect(await sessions.claimWarmDispatch(s.id, T0, 2)).toBe(true);
    expect(await sessions.claimWarmDispatch(s.id, at(60), 2)).toBe(true);
    expect(await sessions.claimWarmDispatch(s.id, at(120), 2)).toBe(false);
    let row = (await sessions.findById(s.id))!;
    expect(row.warmDispatchCount).toBe(2);
    expect(row.warmDispatchWindowStart?.getTime()).toBe(T0.getTime());
    expect(await sessions.claimWarmDispatch(s.id, at(3600), 2)).toBe(true);
    row = (await sessions.findById(s.id))!;
    expect(row.warmDispatchCount).toBe(1);
    expect(row.warmDispatchWindowStart?.getTime()).toBe(at(3600).getTime());
  });

  it("parallel warm-ups cannot overshoot the hour's count", async () => {
    const s = await seed((await user()).id);
    const claims = await Promise.all([0, 1, 2, 3, 4].map((i) => sessions.claimWarmDispatch(s.id, at(i), 3)));
    expect(claims.filter(Boolean)).toHaveLength(3);
  });
});
