import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";
import type { JobDescriptionRow } from "../../src/db/pg/schema.js";
import { bearer, createTestEnv, createUser, TEST_INTERNAL_KEY, type TestEnv } from "../support/harness.js";
import { seedCompany, seedJd, seedRoleConfig, seedSession } from "./helpers.js";

/**
 * The usage limits over HTTP: the retake cooldown on a plain booking, the caps on open bookings and on live rounds
 * per 24 hours, the self-serve trial, the warm-up limit, the per-user rate limits and the preferences in the live
 * context. Each limit is set small here; the service-level rules are in test/services/interviewLimits.test.ts.
 */

let env: TestEnv;
let jd: JobDescriptionRow;

const SESSIONS = "/api/v1/interviews/sessions";
const live = (id: string) => `${SESSIONS}/${id}/live`;
const DAY = 864e5;
let slot = 0;
const nextSlot = () => new Date(Date.now() + 30 * DAY + ++slot * 2 * 3_600_000).toISOString();
const body = (over: Record<string, unknown> = {}) => ({ jobDescriptionId: jd.id, roundType: "dsa", scheduledAt: nextSlot(), timezone: "Asia/Kolkata", ...over });

beforeAll(async () => {
  env = await createTestEnv(
    {
      LIVE_INTERVIEWER_AVAILABLE: "true", OPEN_BOOKINGS_CAP: "2", LIVE_ROUNDS_PER_DAY_CAP: "2", SELF_SERVE_TRIAL_ROUNDS: "1",
      WARM_DISPATCHES_PER_HOUR: "2",
    },
    { interviewRateLimits: { reschedule: { limit: 2, windowMs: 60_000 }, prepRetry: { limit: 1, windowMs: 60_000 } } },
  );
  await seedCompany(env, "google", "Google");
  await seedRoleConfig(env, { company: "google", role: "software-engineer", level: "sde1" });
  jd = await seedJd(env);
});
afterAll(() => env.close());
beforeEach(() => {
  env.fetch.reset();
  env.fetch.on("POST", /CreateDispatch$/, {});
  env.fetch.on("POST", /ListParticipants$/, { participants: [] });
  env.fetch.on("POST", /ListDispatch$/, { agent_dispatches: [] });
});

describe("POST /interviews/sessions under the limits", () => {
  it("409 round_cooldown for a plain booking while that JD and round type is cooling down", async () => {
    const user = await createUser(env);
    const until = new Date(Date.now() + 6 * DAY);
    await seedSession(env, user.id, jd, { status: "COMPLETED", scheduledAt: new Date(Date.now() - DAY), retakeAfter: until });
    const res = await env.http.post(SESSIONS).set("Authorization", await bearer(env, user)).send(body());
    expect(res.status).toBe(409);
    expect(res.body).toEqual({ code: "round_cooldown", message: `you can retake this round after ${until.toISOString().slice(0, 10)}` });
    // Another round type of the same JD is not held.
    expect((await env.http.post(SESSIONS).set("Authorization", await bearer(env, user)).send(body({ roundType: "behavioural" }))).status).toBe(201);
  });

  it("409 open_bookings_limit at the cap; an admin is exempt", async () => {
    const user = await createUser(env);
    const authz = await bearer(env, user);
    expect((await env.http.post(SESSIONS).set("Authorization", authz).send(body())).status).toBe(201);
    expect((await env.http.post(SESSIONS).set("Authorization", authz).send(body({ roundType: "lld" }))).status).toBe(201);
    const third = await env.http.post(SESSIONS).set("Authorization", authz).send(body({ roundType: "behavioural" }));
    expect(third.status).toBe(409);
    expect(third.body.code).toBe("open_bookings_limit");

    const admin = await bearer(env, await createUser(env, { role: "ADMIN" }));
    for (const roundType of ["dsa", "lld", "behavioural"]) {
      expect((await env.http.post(SESSIONS).set("Authorization", admin).send(body({ roundType }))).status).toBe(201);
    }
  });

  it("the self-serve trial: a plain USER books one round, then 403 trial_rounds_used; /users/me shows what is left", async () => {
    const user = await createUser(env, { role: "USER" });
    const authz = await bearer(env, user);
    const me = () => env.http.get("/api/v1/users/me").set("Authorization", authz);
    expect((await me()).body).toMatchObject({ role: "USER", canInterview: true, trialRoundsLeft: 1 });
    expect((await env.http.post(SESSIONS).set("Authorization", authz).send(body())).status).toBe(201);
    expect((await me()).body).toMatchObject({ canInterview: true, trialRoundsLeft: 0 });
    const second = await env.http.post(SESSIONS).set("Authorization", authz).send(body({ roundType: "lld" }));
    expect(second.status).toBe(403);
    expect(second.body.code).toBe("trial_rounds_used");
    // A candidate carries no trial count.
    const candidate = await env.http.get("/api/v1/users/me").set("Authorization", await bearer(env, await createUser(env)));
    expect(candidate.body).toMatchObject({ role: "CANDIDATE", canInterview: true, trialRoundsLeft: null });
  });
});

describe("POST /sessions/:id/live under the daily cap", () => {
  it("429 live_rounds_limit for a new round over the cap; a resume is never refused; an admin is exempt", async () => {
    const user = await createUser(env);
    const authz = await bearer(env, user);
    for (let i = 0; i < 2; i++) {
      const s = await seedSession(env, user.id, jd, { status: "PREP_READY" });
      expect((await env.http.post(live(s.id)).set("Authorization", authz)).status).toBe(200);
    }
    const third = await seedSession(env, user.id, jd, { status: "PREP_READY" });
    const refused = await env.http.post(live(third.id)).set("Authorization", authz);
    expect(refused.status).toBe(429);
    expect(refused.body.code).toBe("live_rounds_limit");
    expect((await env.c.repos.sessions.findById(third.id))?.status).toBe("PREP_READY"); // untouched

    const running = await seedSession(env, user.id, jd, { status: "LIVE_IN_PROGRESS", liveStartedAt: new Date() });
    expect((await env.http.post(live(running.id)).set("Authorization", authz)).status).toBe(200);

    const admin = await createUser(env, { role: "ADMIN" });
    for (let i = 0; i < 3; i++) {
      const s = await seedSession(env, admin.id, jd, { status: "PREP_READY" });
      expect((await env.http.post(live(s.id)).set("Authorization", await bearer(env, admin))).status).toBe(200);
    }
  });
});

describe("the interviewer warm-up", () => {
  it("is held to the hourly count per session and survives a restart: the guard is on the session row", async () => {
    const user = await createUser(env);
    const authz = await bearer(env, user);
    const s = await seedSession(env, user.id, jd, { status: "PREP_READY" });
    expect((await env.http.post(`${live(s.id)}/warm`).set("Authorization", authz)).body).toEqual({ warming: true });
    const row = (await env.c.repos.sessions.findById(s.id))!;
    expect(row.lastDispatchAt).toBeInstanceOf(Date);
    expect(row.warmDispatchCount).toBe(1);
    // Under 30 s later: nothing new is dispatched (the stored stamp says one just went out).
    expect((await env.http.post(`${live(s.id)}/warm`).set("Authorization", authz)).body).toEqual({ warming: true });
    expect(env.fetch.callsTo(/CreateDispatch/)).toHaveLength(1);
  });
});

describe("per-user rate limits on the interview endpoints", () => {
  it("429 rate_limited with Retry-After once a user passes the limit, and only for that user", async () => {
    const user = await createUser(env);
    const authz = await bearer(env, user);
    const s = await seedSession(env, user.id, jd, { status: "SCHEDULED" });
    const move = () => env.http.post(`${SESSIONS}/${s.id}/reschedule`).set("Authorization", authz).send({ scheduledAt: nextSlot(), timezone: "Asia/Kolkata" });
    expect((await move()).status).toBe(200);
    expect((await move()).status).toBe(200);
    const limited = await move();
    expect(limited.status).toBe(429);
    expect(limited.body.code).toBe("rate_limited");
    expect(Number(limited.headers["retry-after"])).toBeGreaterThan(0);

    const other = await createUser(env);
    const theirs = await seedSession(env, other.id, jd, { status: "SCHEDULED" });
    const res = await env.http.post(`${SESSIONS}/${theirs.id}/reschedule`).set("Authorization", await bearer(env, other)).send({ scheduledAt: nextSlot(), timezone: "Asia/Kolkata" });
    expect(res.status).toBe(200);
  });

  it("limits prep retry before the service is asked", async () => {
    const user = await createUser(env);
    const authz = await bearer(env, user);
    const s = await seedSession(env, user.id, jd, { status: "PREP_READY" });
    const retry = () => env.http.post(`${SESSIONS}/${s.id}/prep/retry`).set("Authorization", authz);
    expect((await retry()).body.code).toBe("prep_not_failed");
    expect((await retry()).body.code).toBe("rate_limited");
  });
});

describe("GET /internal/live/sessions/:id/context preferences", () => {
  const ctx = (id: string) => `/api/v1/internal/live/sessions/${id}/context`;

  it("carries the defaults for a candidate who saved nothing", async () => {
    const user = await createUser(env);
    const s = await seedSession(env, user.id, jd, { status: "PREP_READY" });
    const res = await env.http.get(ctx(s.id)).set("X-Internal-Api-Key", TEST_INTERNAL_KEY);
    expect(res.body.preferences).toEqual({ language: "en", voice: "neutral", pace: "normal" });
  });

  it("carries what the candidate saved, resolved over the defaults, and nothing else from their settings", async () => {
    const user = await createUser(env);
    await env.http.patch("/api/v1/users/me/preferences").set("Authorization", await bearer(env, user)).send({ interview: { language: "hinglish", pace: "slower", captions: false } });
    const s = await seedSession(env, user.id, jd, { status: "LIVE_IN_PROGRESS", liveStartedAt: new Date() });
    const res = await env.http.get(ctx(s.id)).set("X-Internal-Api-Key", TEST_INTERNAL_KEY);
    expect(res.status).toBe(200);
    expect(res.body.preferences).toEqual({ language: "hinglish", voice: "neutral", pace: "slower" });
  });
});
