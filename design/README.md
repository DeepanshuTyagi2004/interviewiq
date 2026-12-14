# InterviewIQ — Screen designs

Screenshots of every screen of the InterviewIQ web app as built, plus brand assets.
Product overview and feature list: [`../PROJECT_CONTEXT.md`](../PROJECT_CONTEXT.md).

- **Captured:** 2026-12-14, from the dev deploy (`interviewiq-khaki.vercel.app`), desktop 1440 px wide, light theme, full page.
- **Accounts used:** a seeded test persona (Aarav Mehta, intern, `USER` role) for the student screens, which shows mostly empty states; and the owner's admin account for admin, Intelligence, interview and report screens, which shows real data. Files ending in `-active` or `-sde1` are the owner's filled-in version of a screen.
- **Source of truth for new design work** is still the Claude Design export (`InterviewIQ Landing Page/`, kept local). These screenshots show what is built.

## Brand — `brand/`

| File | What |
|---|---|
| `interviewiq-mark.svg` | The mark (same drawing as `apps/web/app/icon.svg`) |
| `interviewiq-mark-{64,128,256,512,1024}.png` | The mark as PNG, transparent background |
| `interviewiq-logo-lockup.png` | Mark + "InterviewIQ" wordmark, transparent, 4x |
| `interviewiq-logo-lockup-on-white.png` | Same on white |

The mark is a lowercase "i" in glass on a warm-black squircle: the dot is the interviewer's orb, the stem is frosted glass. The wordmark is "Interview" in ink and "IQ" in the brand gradient. The component is `apps/web/components/layout/Logo.tsx`.

## Screens — `screens/`

| Folder | Screen | Route | File(s) |
|---|---|---|---|
| **01-marketing** | Landing | `/` | `landing.png` |
| | Pricing | `/pricing` | `pricing.png` |
| | For colleges | `/for-colleges` | `for-colleges.png` |
| | About | `/about` | `about.png` |
| | Contact | `/contact` | `contact.png` |
| **02-auth** | Log in | `/login` | `login.png` |
| | Sign up | `/signup` | `signup.png` |
| | Forgot password | `/forgot-password` | `forgot-password.png` |
| | Reset password | `/reset-password` | `reset-password.png` (no token) |
| | Verify email | `/verify-email` | `verify-email.png` (no token) |
| **03-dashboard** | Home dashboard | `/dashboard` | `dashboard.png` (new user), `dashboard-active.png` (with results) |
| **05-profile** | Profile | `/profile` | `profile.png` (intern), `profile-sde1.png` (owner) |
| | Profile score explainer | `/profile/score` | `profile-score.png` |
| | Connections (sources) | `/connections` | `connections.png` |
| **06-jobs** | Company library | `/jobs` | `jobs.png` |
| | Company page | `/jobs/c/[slug]` | `company-jobs.png` (Razorpay) |
| | JD roadmap | `/jobs/[jobId]` | `job-detail.png` |
| **07-loops** | Tracks hub | `/loops` | `loops.png` (empty), `loops-active.png` |
| | Track (loop) dashboard | `/loops/[loopId]` | `loop-detail.png` |
| | Processes | `/processes` | `processes.png` |
| | Share an experience | `/experiences` | `experiences.png` |
| **08-interviews** | Mock interviews hub | `/interviews` | `interviews.png` |
| | Session (briefing, progress) | `/interviews/[sessionId]` | `interview-session.png`, `interview-session-alt.png` |
| | Post-interview report | `/interviews/[sessionId]/report` | `interview-report-part1..3.png`, `interview-report-alt-part1..2.png` (long page, split top to bottom) |
| **09-practice** | Practice | `/practice` | `practice.png` (coming soon) |
| | Profile leaderboard | `/leaderboard` | `leaderboard.png` |
| | Help | `/help` | `help.png` |
| **10-settings** | Account | `/settings/account` | `settings-account.png` |
| | Billing | `/settings/billing` | `settings-billing.png` |
| | Notifications | `/settings/notifications` | `settings-notifications.png` |
| | Privacy | `/settings/privacy` | `settings-privacy.png` |
| **11-intelligence** (admin) | Companies tab | `/intelligence?tab=companies` | `intelligence-companies.png` |
| | Runs tab | `?tab=runs` | `intelligence-runs.png` |
| | Problem bank tab | `?tab=problems` | `intelligence-problems.png` |
| | Interview prep tab | `?tab=prep` | `intelligence-prep.png` |
| | Evaluations tab | `?tab=evaluations` | `intelligence-evaluations.png` |
| | Diagnostics tab | `?tab=diagnostics` | `intelligence-diagnostics.png` |
| | Access tab | `?tab=access` | `intelligence-access.png` |
| | Live profile calculation tab | `?tab=live-profile` | `intelligence-live-profile.png` |
| | Company editor | `/intelligence/companies/[id]/edit` | `company-edit.png` |
| **12-admin** (TPO panel) | Validation controls | `/admin/settings` | `admin-settings.png` (built) |
| | Dashboard, students, bulk upload, batches, drives, new drive, reports | `/admin/*` | `admin-*.png` (all "coming soon" placeholders) |

## Not captured

| Screen | Why |
|---|---|
| Onboarding (`/onboarding`: Resume → Profile → Sources → Target) | Both accounts have finished onboarding, so the route redirects to the dashboard. Needs a fresh account. |
| Live interview room (`/interviews/[id]/live`: pre-join, checks, room) | Every stored session is completed, so the route redirects to the report. Needs a booked, prepared round with the live switch on. |
| Process editor (`/processes/[id]`) | Neither account has a custom process. |
| Admin student detail, drive detail (`/admin/students/[id]`, `/admin/drives/[id]`) | Not built: no records to open. |
| `/loops/new`, `/loops/processes`, `/profile/connections` | Redirects to `/jobs`, `/processes` and `/connections`, which are captured. |
| Dark theme, mobile widths | Only desktop light theme was captured. |
