import { randomBytes, randomUUID } from "node:crypto";
import { createServer, type Server } from "node:http";
import { PGlite } from "@electric-sql/pglite";
import { drizzle } from "drizzle-orm/pglite";
import { migrate } from "drizzle-orm/pglite/migrator";
import { MongoClient } from "mongodb";
import supertest from "supertest";
import { inject } from "vitest";
import { createApp } from "../../src/app.js";
import { type Config, loadConfig } from "../../src/config.js";
import { createContainer, type Container } from "../../src/container.js";
import { collections, ensureMongoIndexes, type MongoCollections } from "../../src/db/mongo/client.js";
import { type Database, MIGRATIONS_FOLDER } from "../../src/db/pg/client.js";
import * as schema from "../../src/db/pg/schema.js";
import type { UserRow } from "../../src/db/pg/schema.js";
import type { Role } from "../../src/domain/enums.js";
import type { AuthRateLimits, InterviewRateLimits } from "../../src/http/rateLimit.js";
import { silentLogger } from "../../src/lib/logger.js";
import { FakeFetch } from "./fakeFetch.js";
import { FakeMailer } from "./fakeMailer.js";

export const TEST_INTERNAL_KEY = "test-internal-key";
export const TEST_TOKEN_KEY = randomBytes(32).toString("base64");

/** A valid config with test values; override any env var. */
export function testConfig(env: Record<string, string> = {}): Config {
  return loadConfig({
    NODE_ENV: "test",
    LOG_PRETTY: "false",
    DATABASE_URL: "postgres://unused:unused@localhost:5432/unused",
    MONGODB_URI: "mongodb://unused",
    GOOGLE_CLIENT_ID: "google-client-id",
    GOOGLE_CLIENT_SECRET: "google-client-secret",
    JWT_SECRET: "test-jwt-secret-that-is-at-least-32-bytes-long!!",
    GITHUB_OAUTH_CLIENT_ID: "gh-client-id",
    GITHUB_OAUTH_CLIENT_SECRET: "gh-client-secret",
    GITHUB_TOKEN_KEY: TEST_TOKEN_KEY,
    INTERNAL_API_KEY: TEST_INTERNAL_KEY,
    LIVEKIT_URL: "wss://livekit.test",
    LIVEKIT_API_KEY: "lk-key",
    LIVEKIT_API_SECRET: "lk-secret-lk-secret-lk-secret-lk-secret",
    AI_SERVICE_BASE_URL: "http://ai.test",
    // Route/service suites assert the frozen v4 path; v5 is covered by its own domain/service tests.
    PROFILE_SCORING_POLICY: "v4",
    // One test user books and goes live far more often than a real one: the usage caps are off unless a test sets them.
    LIVE_ROUNDS_PER_DAY_CAP: "0",
    OPEN_BOOKINGS_CAP: "0",
    WARM_DISPATCHES_PER_HOUR: "1000000",
    ...env,
  });
}

/** Fresh in-process Postgres (PGlite) with all migrations applied. */
export async function createTestDb(): Promise<{ db: Database; close: () => Promise<void> }> {
  const client = new PGlite();
  const db = drizzle(client, { schema });
  await migrate(db, { migrationsFolder: MIGRATIONS_FOLDER });
  return { db: db as unknown as Database, close: () => client.close() };
}

/** A fresh database on the shared in-memory mongod. */
export async function createTestMongo(): Promise<{ mongo: MongoCollections; close: () => Promise<void> }> {
  const client = await MongoClient.connect(inject("mongoUri"));
  const db = client.db(`test_${randomUUID().replaceAll("-", "")}`);
  const mongo = collections(db);
  await ensureMongoIndexes(mongo);
  return {
    mongo,
    close: async () => {
      await db.dropDatabase();
      await client.close();
    },
  };
}

export interface TestEnv {
  c: Container;
  db: Database;
  mongo: MongoCollections;
  fetch: FakeFetch;
  /** Captures verify/reset emails (the app never logs links in tests). */
  mailer: FakeMailer;
  http: ReturnType<typeof supertest>;
  close: () => Promise<void>;
}

/**
 * Every supertest request comes from 127.0.0.1, so the production auth rate limits would trip
 * across unrelated tests. Tests get effectively-unlimited defaults; rate-limit tests pass tiny ones.
 */
const UNLIMITED = { limit: 1_000_000, windowMs: 60_000 };
const TEST_AUTH_RATE_LIMITS: AuthRateLimits = {
  loginPerIpEmail: UNLIMITED,
  loginPerIp: UNLIMITED,
  register: UNLIMITED,
  forgotPassword: UNLIMITED,
  resendVerification: UNLIMITED,
};

/** One test user books and goes live many times over: the per-user interview limits are unlimited too unless a test sets one. */
const TEST_INTERVIEW_RATE_LIMITS: InterviewRateLimits = {
  booking: UNLIMITED,
  reschedule: UNLIMITED,
  prepRetry: UNLIMITED,
  warm: UNLIMITED,
  readinessWithSession: UNLIMITED,
  goLive: UNLIMITED,
};

/** Full app wiring against PGlite + in-memory Mongo, with all outbound HTTP stubbed. */
export async function createTestEnv(
  env: Record<string, string> = {},
  opts: { authRateLimits?: Partial<AuthRateLimits>; interviewRateLimits?: Partial<InterviewRateLimits> } = {},
): Promise<TestEnv> {
  const pg = await createTestDb();
  const m = await createTestMongo();
  const fetch = new FakeFetch();
  const mailer = new FakeMailer();
  const c = createContainer({
    config: testConfig(env),
    log: silentLogger(),
    db: pg.db,
    mongo: m.mongo,
    fetch: fetch.fetch,
    mailer,
    authRateLimits: { ...TEST_AUTH_RATE_LIMITS, ...opts.authRateLimits },
    interviewRateLimits: { ...TEST_INTERVIEW_RATE_LIMITS, ...opts.interviewRateLimits },
  });
  const server = await listenOnLoopback(createApp(c));
  return {
    c,
    db: pg.db,
    mongo: m.mongo,
    fetch,
    mailer,
    http: supertest(server),
    close: async () => {
      await c.background.drain();
      server.closeAllConnections();
      await new Promise<void>((resolve) => server.close(() => resolve()));
      await Promise.all([pg.close(), m.close()]);
    },
  };
}

/**
 * One server per test env, bound explicitly to 127.0.0.1. Handing supertest the bare app instead
 * makes it `listen(0)` on every request on the wildcard address — and on macOS a request to
 * 127.0.0.1:<port> then reaches any *other* local process bound to that exact address/port (dev
 * servers, mongod), producing random 403/404s under load.
 */
async function listenOnLoopback(app: Parameters<typeof createServer>[1]): Promise<Server> {
  const server = createServer(app);
  server.unref(); // never keep the test worker alive on its own
  await new Promise<void>((resolve, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", () => resolve());
  });
  return server;
}

let userSeq = 0;

/**
 * A signed-in user. Unless `role: "USER"` is passed the user is a CANDIDATE (a plain USER cannot give
 * interviews, so most tests that book or go live need one); `role: "ADMIN"` promotes to admin.
 */
export async function createUser(env: Pick<TestEnv, "c">, opts: { role?: Role; email?: string; name?: string; onboardingComplete?: boolean } = {}): Promise<UserRow> {
  userSeq++;
  const user = await env.c.repos.users.upsertByGoogleSub({
    googleSub: `google-sub-${userSeq}-${randomUUID()}`,
    email: opts.email ?? `user${userSeq}-${randomUUID().slice(0, 8)}@example.com`,
    name: opts.name ?? `User ${userSeq}`,
    promoteToAdmin: opts.role === "ADMIN",
  });
  const role = opts.role ?? "CANDIDATE";
  let row = user;
  if (role === "CANDIDATE") row = (await env.c.repos.users.updateRole(user.id, "CANDIDATE")) ?? user;
  if (opts.onboardingComplete) return (await env.c.repos.users.markOnboardingComplete(user.id))!;
  return row;
}

/** `Authorization: Bearer ...` header value for a user. */
export async function bearer(env: Pick<TestEnv, "c">, user: UserRow): Promise<string> {
  return `Bearer ${await env.c.jwt.createAccessToken(user)}`;
}
