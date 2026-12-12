import type { UserRow } from "../db/pg/schema.js";
import { ApiError } from "../lib/errors.js";
import type { InterviewSessionRepository, UserRepository } from "../repositories/pg.js";

/**
 * Who may give mock interviews (spec 2026-10-21): CANDIDATE and ADMIN. The role is read from the
 * database on every call, never from the access token, so a promotion works at once and a stale
 * token cannot grant or keep access.
 *
 * Usage limits live here too (2026-12-12), all server-enforced and all settings (`config.interviews`):
 * - a self-serve trial: with SELF_SERVE_TRIAL_ROUNDS above 0 a plain USER may book and take that many rounds;
 * - a cap on bookings that have not started (each one starts a paid prep), held inside the booking's lock;
 * - a cap on live rounds started in a rolling 24 hours, checked when a round goes live (never on a resume).
 * Admins are exempt from both caps.
 */
export const interviewAccessRequired = () =>
  new ApiError(403, "interview_access_required", "Interview access has not been granted to your account yet. Ask an admin.");

export const trialRoundsUsed = (rounds: number) =>
  new ApiError(403, "trial_rounds_used", `You have used your ${rounds} free practice ${rounds === 1 ? "round" : "rounds"}. Ask an admin for interview access to book more.`);

export const openBookingsLimit = (cap: number) =>
  new ApiError(409, "open_bookings_limit", `You already have ${cap} interviews booked that have not started. Take or cancel one before you book another.`);

export const liveRoundsLimit = (cap: number, nextAt: Date) =>
  new ApiError(429, "live_rounds_limit", `You have started ${cap} live rounds in the last 24 hours. You can start the next one after ${nextAt.toISOString().slice(0, 16)}Z.`);

export interface InterviewLimits {
  /** Rounds a plain USER may book and take without promotion; 0 = no self-serve trial. */
  selfServeTrialRounds: number;
  /** Live rounds a user may start in a rolling 24 hours; 0 = no cap. */
  liveRoundsPerDay: number;
  /** Bookings a user may hold that have not started; 0 = no cap. */
  openBookings: number;
}

export const NO_INTERVIEW_LIMITS: InterviewLimits = { selfServeTrialRounds: 0, liveRoundsPerDay: 0, openBookings: 0 };

/** The caps a booking must hold; the repository checks them again inside the booking's lock. 0 = not capped. */
export interface BookingCaps {
  openBookings: number;
  trialRounds: number;
}

/** What `GET /users/me` says about interview access. */
export interface InterviewAccessView {
  /** The account may act on interviews (join, reschedule, retry prep). Booking a new round can still be refused by a cap. */
  canInterview: boolean;
  /** Free rounds left on the self-serve trial; null when the account is not on the trial (a CANDIDATE or ADMIN, or the trial is off). */
  trialRoundsLeft: number | null;
}

const DAY_MS = 24 * 60 * 60_000;
type Sessions = Pick<InterviewSessionRepository, "countTrialRoundsUsed" | "findLiveStartsSince">;

export class InterviewAccess {
  constructor(
    private readonly users: Pick<UserRepository, "findById">,
    private readonly sessions: Sessions | null = null,
    private readonly limits: InterviewLimits = NO_INTERVIEW_LIMITS,
  ) {}

  private get trialRounds(): number {
    return this.sessions ? this.limits.selfServeTrialRounds : 0;
  }

  /** May this user act on an interview they hold (reschedule, retry prep, warm, go live)? */
  async assertCanInterview(userId: string): Promise<void> {
    const user = await this.users.findById(userId);
    if (!user || !(await this.view(user)).canInterview) throw interviewAccessRequired();
  }

  /**
   * May this user book a new round? Returns the caps that booking must hold. A trial user needs a free trial
   * round; the open-bookings cap applies to everyone but admins.
   */
  async assertCanBook(userId: string): Promise<BookingCaps> {
    const user = await this.users.findById(userId);
    if (!user) throw interviewAccessRequired();
    if (user.role === "ADMIN") return { openBookings: 0, trialRounds: 0 };
    if (user.role === "CANDIDATE") return { openBookings: this.limits.openBookings, trialRounds: 0 };
    const trial = this.trialRounds;
    if (trial <= 0) throw interviewAccessRequired();
    if ((await this.sessions!.countTrialRoundsUsed(user.id)) >= trial) throw trialRoundsUsed(trial);
    return { openBookings: this.limits.openBookings, trialRounds: trial };
  }

  /** The rolling 24-hour cap on live rounds. Call only when a round is about to go live, never on a resume. */
  async assertCanGoLive(userId: string, now: Date = new Date()): Promise<void> {
    const cap = this.limits.liveRoundsPerDay;
    if (cap <= 0 || !this.sessions) return;
    const user = await this.users.findById(userId);
    if (user?.role === "ADMIN") return;
    const starts = await this.sessions.findLiveStartsSince(userId, new Date(now.getTime() - DAY_MS));
    if (starts.length < cap) return;
    // The next round opens when the oldest of the last `cap` starts leaves the window.
    const oldestCounted = starts[starts.length - cap]!;
    throw liveRoundsLimit(cap, new Date(oldestCounted.getTime() + DAY_MS));
  }

  async view(user: Pick<UserRow, "id" | "role">): Promise<InterviewAccessView> {
    if (user.role === "CANDIDATE" || user.role === "ADMIN") return { canInterview: true, trialRoundsLeft: null };
    const trial = this.trialRounds;
    if (trial <= 0) return { canInterview: false, trialRoundsLeft: null };
    const used = await this.sessions!.countTrialRoundsUsed(user.id);
    // A round already booked or taken on the trial stays usable; one promoted and demoted past the trial does not.
    return { canInterview: used <= trial, trialRoundsLeft: Math.max(0, trial - used) };
  }
}
