# InterviewIQ — Project Context

> One-document overview of what InterviewIQ is, who it is for, and every feature it has (built, partly built and planned).
> Last updated: 2026-12-14. Screen designs live in [`design/`](design/README.md).
> Deeper references: [`README.md`](README.md) (setup, architecture), [`docs/PROJECT_OVERVIEW.md`](docs/PROJECT_OVERVIEW.md) (pitch), `CLAUDE.md` files (engineering rules), and the docs folders listed at the end.

---

## 1. What it is

InterviewIQ is an **AI-powered mock interview platform for software engineers**. A voice-driven AI interviewer, which already knows the candidate's resume and coding-platform profiles, runs a target company's real interview process for a specific job description (JD), round by round. After each round the candidate gets a scored, structured debrief that shows what a strong answer looked like and what to study next.

In one line: **pick a company and a role, see its real interview loop, practise each round with an AI interviewer that knows you, and get scored until you are interview-ready.**

## 2. Who it is for

| Audience | What they need |
|---|---|
| **Students** preparing for campus placements. First market: Tier 2/3 Indian engineering colleges. | Realistic practice for the companies that visit their campus. Typical profile: strong LeetCode, thin GitHub, often no real LinkedIn. |
| **Working professionals** preparing for a job switch. | Company-specific practice at their level (SDE 1 to Distinguished), built from real work experience. |
| **Colleges** (Training & Placement Officers, TPOs) | Make a whole batch interview-ready and show companies readiness data. |
| **Companies** (later) | Exclusive openings, and a pre-screened top layer of candidates who already cleared that company's mock loop. |

## 3. Why it exists

Real interview practice is scarce, expensive and inconsistent:

- Peer platforms (Pramp, Interviewing.io) depend on another person's time and skill, and default to fluent English.
- LeetCode is solo problem solving; it does not simulate an interview (talking, hints, follow-ups, time pressure).
- Paid human mock interviews are costly and vary by interviewer.

InterviewIQ gives every candidate unlimited, company-specific, voice-based mock interviews with an interviewer personalised to their own data.

## 4. Go-to-market (phased)

1. **Universities (B2B)** — sold to college TPOs to make students interview-ready; readiness reports help the college attract recruiters.
2. **Public launch (B2C, in parallel)** — any student or professional can build a profile and practise.
3. **Company partnerships** — partner companies post exclusive openings on the platform.
4. **Automated hiring** — automate early-stage hiring by supplying candidates who already cleared the company's mock loop.

---

## 5. The candidate journey

1. **Sign up** (Google or email + password) → **onboarding**: upload a resume, review the prefilled profile, connect sources, optionally pick a target role.
2. **Connect sources** (all optional): GitHub, LeetCode, Codeforces, AtCoder, CodeChef, takeUforward, LinkedIn PDF, resume.
3. **Pick a target company, then one of its JDs.**
4. **See that JD's interview process**: the rounds, as close to the company's real process as possible, built by a background research job from interview experiences found on the web.
5. **Start a track (loop)**: a per-JD dashboard that fills in as rounds are booked and taken.
6. **Optionally edit the process** (add, remove or change rounds). An edited process becomes a **standalone** interview: fully analysed, but it never counts toward the company loop or readiness.
7. **Book round 1.** Prep starts at once; the AI builds an interview blueprint for this candidate, company, JD and round.
8. **Take the round** in the live room: voice conversation, code editor, whiteboard, proctoring.
9. **Read the report**: per-question feedback tied to quoted moments, strong answers, topics to study, a 0-10 score and a verdict.
10. **Round gating**: score at or above the pass mark unlocks the next round; below it, a 7 or 14 day retake cooldown.
11. **Readiness**: clearing rounds of an unedited loop raises the JD's readiness level (Getting started → Progressing → Nearly ready → **Interview-ready**). Clearing every round unlocks a shareable readiness report (planned).

---

## 6. Features in detail

Status key: **Built** · **Beta** · **Placeholder** (screen exists, shows "coming soon") · **Planned** (not started).

### 6.1 Marketing site — Built
- **Landing page** (`/`): product pitch, how it works, call to action.
- **Pricing** (`/pricing`): shows "Plans are being finalised."
- **For colleges** (`/for-colleges`): the B2B pitch to TPOs.
- **About** (`/about`) and **Contact** (`/contact`: book a demo, get help with an account).

### 6.2 Accounts and authentication — Built
- Sign up and log in with **Google OAuth** or **email + password** (scrypt hashes).
- Email verification, forgot password, reset password screens. Verification and reset links are logged to the server console until a mail provider is chosen.
- Auth is owned by the backend: custom HS256 JWT access token held in memory, plus an httpOnly refresh cookie. No NextAuth/Clerk.
- **Roles**: `USER`, `CANDIDATE`, `ADMIN`. Only `CANDIDATE` and `ADMIN` can book, reschedule, retry prep or join a live interview. Admins change roles in Intelligence → Access.

### 6.3 Onboarding — Built
Four steps: **Resume → Profile → Sources → Target**.
- Upload a resume; the AI service parses it and prefills the profile (work and internship history, education and CGPA, skills, projects, achievements with metrics). Headshots are stripped.
- Review and fix the profile, including the **current engineering level** (one shared enum: `intern`, `fresher`, `sde1`, `sde2`, `sde3`, `staff`, `principal`, `distinguished`).
- Connect sources (optional).
- Pick a target role (optional).
- The app shell redirects anyone who has not finished onboarding back to it.

### 6.4 Profile Builder (Module 01) — Built
Turns every connected source into one **descriptive** profile summary.
- **Collectors** fetch public data and normalise it into one `ProfileFragment` per source, stored in MongoDB.
- **Hash-based change detection**: synthesis runs only when a fragment's content hash changes (about 70% fewer LLM calls).
- **Async synthesis** in the AI service produces a `ProfileSummary` with three fixed bullet categories:
  - `most_used_skills` — every skill carries cross-source evidence (e.g. "GitHub 52%, LeetCode preferred, resume claimed").
  - `crucial_achievements` — every achievement carries its source.
  - `noticeable_things` — observations that stand out across sources.
  - plus an optional short narrative and declarative `ui_components` (activity heatmap, language bar chart, LeetCode topic radial, and so on) that the frontend renders.
- **No scores inside the summary.** It describes ("412 problems solved: 78 Easy, 268 Medium, 66 Hard"), it never ranks.
- Sources are additive: a useful summary comes from any subset, even resume + LeetCode alone.

### 6.5 Sources and connections — Built
Screen: `/connections` (public data only; every source optional).

| Source | How | What is used | Refresh |
|---|---|---|---|
| **GitHub** | OAuth + GraphQL API | languages by bytes, account age, top active repos, profile README, contribution graph, external PRs/issues, merged PRs to others' repos. Skips forks, raw commit counts, tutorial repos, anything private. | Weekly |
| **LeetCode** | (sourcing method still an open decision) | solved count and difficulty split, topic counts, contest rating and percentile, acceptance rate, recent activity, streaks | Bi-weekly |
| **Resume (PDF)** | Upload, parsed by the AI service | history, education, skills, projects, achievements | On demand |
| **LinkedIn** | User uploads LinkedIn's own "Save to PDF" export; nothing fetched from LinkedIn | profile sections only (no posts) | On upload |
| **Codeforces** | Official API | rating history, problems | Weekly |
| **AtCoder** | History JSON + AtCoder Problems | rating, solves | Weekly |
| **CodeChef** | Public profile page | rating, solves | Weekly |
| **takeUforward (TUF)** | Profile page + public API; linked handles auto-connect | progress, linked platforms | Weekly |

### 6.6 Profile page and profile score — Built (score in Beta)
- `/profile`: the descriptive summary, visual components, and connected sources.
- **Profile score (beta)**: a separate, explainable contract. It evaluates the profile against the user's selected level using the shared eight levels, with coverage shown. Source data is taken as correct (no confidence weighting); a missing part counts as 0. It never changes interview results or readiness.
- `/profile/score`: a score explainer showing how the number was built.
- **Profile leaderboard (beta)** (`/leaderboard`): opt-in and same-level only, never a global cross-level ranking.

### 6.7 Job library and JD fit — Built
- `/jobs`: library of researched companies and their roles.
- `/jobs/c/[slug]`: a company page with its roles.
- `/jobs/[jobId]`: a JD roadmap: the role, its level, and its suggested interview process.
- **JD fit** ("72% match") on every role card: how well the user's resume, GitHub and coding profiles match that JD across skills, domain, role, experience and round topics, weighted by the JD's level. Rules only (keyword dictionary, no LLM), computed on request, never stored. Roles two or more levels above the user are capped at 40 and labelled a stretch role. Never worded as eligibility; never affects scores or readiness.
- **Practice templates**: 48 simulated practice profiles per company (8 levels × 6 role families), labelled as templates and excluded from readiness.

### 6.8 Company research pipeline — Built
- An always-on background job in the AI service researches companies: it finds interview experiences on the web and builds a **brief** per company and role (rounds, topics, formats, reported questions).
- Company tags on questions carry `reported` or `inferred` evidence.
- Admins watch runs, traces and budgets in the Intelligence console (6.15).

### 6.9 Tracks, processes and the loop dashboard (Module 02) — Built
- `/loops` ("My tracks"): every JD the user is preparing for, with schedule and target tabs. A track starts from a role on `/jobs`.
- `/loops/[loopId]`: the per-JD loop dashboard: rounds, their state (locked, open, booked, passed, cooling down), scores and the readiness level.
- `/processes` and `/processes/[processId]`: a **node-graph process editor**. Create a process from scratch, copy a suggested one, or copy your own.
  - 109 runnable round presets and 12 reference steps across 17 categories; at most 12 rounds and 12 reference steps per process.
  - Booking snapshots the round's settings.
  - **An edited process is standalone**: analysed in full, never counted toward the official loop or readiness.
- `/experiences`: share an interview experience (form plus a guide), which feeds research.

### 6.10 Mock interview booking and prep — Built
- `/interviews` ("Mock interviews"): book a round and see all sessions.
- **Round length**: 30, 35, 40 or 45 minutes, drawn at booking; a not-yet-booked round shows as "30-45 min". A reschedule keeps the length; a retake draws again.
- **Prep starts at booking.** The AI service builds an **interview blueprint**:
  - Problems chosen deterministically from the problem bank by company, JD and round, never one the candidate already got. Every DSA round has two problems; the second is given only if the first went well.
  - Answer keys built ahead and cached per problem (DSA solutions sandbox-checked against source examples).
  - An interviewer persona, a timed arc, per-question playbooks (condition → action branches), versioned policies and evaluation signals.
  - A **round shape** from a fixed library orders the conversation (never one of the candidate's last two).
  - **Round packs** hold the rules per round type: DSA, online assessment, system design, LLD, behavioural, hiring manager. A coding round with a behavioural part (e.g. Amazon "Coding + Leadership Principles") also asks two principle questions first.
- `/interviews/[sessionId]`: the session page shows friendly prep steps and a **briefing** (interviewer, format, duration). The candidate never sees topics, problems or difficulty.
- **Session states**: `PREP_QUEUED`, `PREP_READY`, `PREP_FAILED` (retry, 3 per hour), `LIVE_IN_PROGRESS`, `COMPLETED`, `ABORTED_TECHNICAL`.
- A reconcile job re-prepares ready sessions whose inputs change, until 30 minutes before the slot. Infrastructure failures re-run automatically (twice per hour) before the candidate sees "we couldn't prepare".

### 6.11 Problem bank — Built
- Index of what companies have asked (community datasets + research briefs: titles, URLs, tags) plus content per problem.
- **DSA content is source-grounded**: a reworded statement, the source's two validated examples, hints, follow-ups and tags (status `verified`). No solutions are stored in the bank.
- Design, LLD, behavioural and HR content is generated (status `generated`).
- **Nothing unverified is ever stored**; the repository refuses it.

### 6.12 Live interview room (Module 03) — Built, behind a switch
Entry needs the global switch `LIVE_INTERVIEWER_AVAILABLE=true` (default false) and the `CANDIDATE` or `ADMIN` role.
- **Pre-join and checks**: camera, microphone and full-screen checks, then "Enter interview".
- **Voice AI interviewer** over LiveKit, with speech-to-text (Sarvam in code-mix mode for Hindi/English, or Deepgram) and an LLM "talker" plus a "director" that reads the round and decides moves.
- **Code editor and whiteboard** in the room; their state survives reconnects.
- **Ask interviewer** push-to-talk button: "your next words go to the interviewer". Mute/unmute; end interview with confirmation.
- **Talk vs thinking aloud**: the interviewer tells speech addressed to it from thinking aloud or reading aloud (rules, then a fast model check, plus voice loudness as evidence), and nudges after 10 s of silence.
- **Realistic conduct**: hint ladders, a minimum thinking time on each problem before it can count as a struggle, decides whether to grant a request for a different problem (bounded by hard limits), never says durations aloud, answers every candidate question.
- **Proctoring**: enforced full screen (leaving pauses the round), camera, screen share, keyboard lock, clipboard and external-display checks.
- **Faults end the round as technical** and are always recorded (voice error, dead speech-to-text, billing refusal).

### 6.13 Post-interview report, score and gating (Module 04) — Built (values are drafts)
- After the round, two LLM graders grade each part and a third breaks ties; code computes a **0-10 score**, a verdict and an outcome (`passed`, `below_pass`, `auto_fail`, `unscorable`).
- `/interviews/[sessionId]/report` tabs: **Overview · Score build-up · Scenarios and questions · Work on · Delivery** (words and timing only, no audio) **· Conduct & integrity · Transcript**.
- Every point is tied to a quoted moment; each question shows the strong answer, and code or whiteboard answers are shown in place.
- **Disputes**: dispute one question or area, 3 per report within 14 days; a re-check never lowers a score.
- **Pass mark** (by level, company tier and hard round) is fixed at booking. Below it: 7 or 14 day retake cooldown. Passing unlocks the next round. "Retake now" appears for below-pass or unscorable rounds once allowed.
- **Gating is enforced by the server**; the UI only reflects it.
- **Readiness** counts rounds passed on official (unedited) loops only, and is never shown as a badge or as company endorsement ("Interview-ready · Meesho SDE I mock process", never "Meesho certified").

### 6.14 Dashboard — Built
`/dashboard`: greeting, quick tiles, next round, readiness, calendar, week agenda, recent results, researched companies.

### 6.15 Intelligence console (admins) — Built
`/intelligence`, admin only. Tabs:
- **Companies** — company list, company detail and edit (enrichment editor, rounds canvas / role editor).
- **Runs** — research runs with trace trees and budget meters.
- **Problem bank** — browse the bank.
- **Interview prep** — every prep run and its blueprint viewer, to diagnose preps.
- **Evaluations** — grading runs and their detail.
- **Diagnostics** — system health checks.
- **Access** — change user roles (USER / CANDIDATE / ADMIN).
- **Live profile calculation** — watch profile scoring compute live.

### 6.16 Settings and help — Built
- `/settings/account`, `/settings/notifications`, `/settings/privacy`, `/settings/billing` ("Nothing to pay for right now", plus a Colleges card).
- `/help`: FAQ, keyboard shortcuts, "Still stuck?" contact.

### 6.17 University admin panel (Module 05) — Mostly placeholder
Separate admin shell at `/admin/*`, admin only.
- **Built**: `/admin/settings` — validation controls.
- **Placeholder**: dashboard, students roster (+ bulk upload, student detail), batches, placement drives (+ new, drive detail), reports.

### 6.18 Practice — Placeholder
`/practice` shows "Practice is coming soon".

### 6.19 Planned (Phase 2+)
Billing (Razorpay; webhook route exists), notifications engine, cross-round interview score, interview leaderboards, shareable readiness report, job discovery and gap analysis, adaptive Q&A, live coding environment refinements, integrity and anti-cheating, community, hiring-partner integration (exclusive openings, automated early-stage hiring), analytics and insights.

---

## 7. Product rules that never break

- **Describe in the profile summary, score separately.** No score, rank or comparison inside the `ProfileSummary`; scores live in separate contracts.
- **Evidence on every claim**: every skill has cross-source evidence, every achievement a source, every interview score point a quoted moment.
- **Only unedited official loops count** toward loop progress, readiness and Interview-ready status.
- **No badges, no implied endorsement** by any company.
- **Gating is server-enforced.**
- **The candidate never sees** the planned topics, problems or difficulty before a round.
- **No LinkedIn scraping** or third-party LinkedIn data; no LinkedIn post analysis.
- **Privacy**: public source data only; resume headshots stripped.
- **Formulas are product decisions**: pass marks, cooldowns, weights and readiness mapping are versioned constants the owner confirms.

## 8. Architecture

Monorepo (pnpm workspaces + Turborepo):

```
interviewiq/
  apps/web/          Next.js 16 (App Router), React 19, TypeScript, Tailwind 3, shadcn/ui, TanStack Query
  apps/api/          Node 22 / Express 5 / TypeScript, Drizzle (Postgres), MongoDB driver, jose JWT, LiveKit SDK
  apps/ai-service/   Python 3.11 FastAPI: all LLM logic (research briefs, resume parse, synthesis,
                     problem bank, blueprints, live interviewer worker, grading)
  packages/contracts/openapi.yaml   the contract between web, api and ai-service
  infra/             docker-compose (local) + env template
  design/            screenshots of every screen + brand assets
```

- **Data**: Postgres (Supabase) for users, tokens, companies, JDs, sessions, connections; MongoDB (Atlas) for profiles, fragments, problem bank, briefs, blueprints.
- **LLMs**: OpenRouter only. DeepSeek fast/smart tiers, Claude Haiku as fallback and grading tie-break, MiniMax as second grader. About $0.017 per prep, $0.018 per grading.
- **Voice**: LiveKit Cloud agent worker; Sarvam or Deepgram speech-to-text.
- **Hosting (dev)**: Vercel (web), Render (api + ai-service), LiveKit Cloud (voice worker).
- **Background jobs**: in-process schedulers (research, reconcile, key review sweeps).

## 9. Module status

| # | Module | Status |
|---|---|---|
| 01 | Profile Builder | Built (current focus) |
| 02 | Job / Loop Setup | Built |
| 03 | Live Interview Session | Built, behind `LIVE_INTERVIEWER_AVAILABLE` |
| 04 | Post-Interview Report | Built; scoring values are drafts |
| 05 | University Admin Panel | Placeholder (validation controls only) |
| 06 | Platform Essentials | Auth built; billing and notifications pending |

## 10. Open decisions (owner)

LeetCode sourcing (scrape vs paste-in vs unofficial API) · voice pipeline choice · background queue · synthesis prompt template (product IP) · tutorial-repo detection heuristic · all scoring formulas, pass marks, cooldown length, readiness mapping and leaderboard rules · which scoring features ship in the MVP · grading model and budget · DRAFT interviewer and grader prompt wording.

## 11. Where to read more

- Setup and architecture: [`README.md`](README.md)
- Pitch: [`docs/PROJECT_OVERVIEW.md`](docs/PROJECT_OVERVIEW.md)
- Engineering rules: `CLAUDE.md`, `apps/web/CLAUDE.md`, `apps/api/CLAUDE.md`
- API docs (`apps/api/docs/`): `auth.md`, `jd-fit.md`, `linkedin-import.md`, `profile-scoring-beta.md`, `profile-scoring-v5.md`, `round-gating.md`, `validation-controls.md`, `sources/platform-analyzers.md`
- AI service docs (`apps/ai-service/docs/`): `evaluation.md`, `question-bank.md`, `round-packs.md`, `interviewer/` (architecture, invariants, footguns, tuning, audits, incidents)
- Web: `apps/web/docs/brand-identity.md`
- Specs: `docs/superpowers/specs/`
