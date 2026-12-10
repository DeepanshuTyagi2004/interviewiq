# Live-round incidents

One record per live round that went wrong. Name the file `YYYY-MM-DD-<session prefix>.md`. Never put the candidate's name, email, resume details or account id in a record: say "the candidate". Earlier incidents (781a1f0a, 3e574171, bf82d318, b4193ae0...) are cited in code comments and the root `CLAUDE.md` but have no record here.

| Date | Session | Round | What went wrong | Status | Record |
| --- | --- | --- | --- | --- | --- |
| 2026-12-10 | 03bc5a6f | DSA, 30 min | Tool-call text spoken; problem left early with a false "time is up" and no hint; ending announced with no end order; ~10 cut-ins; one question repeated while the candidate was on the right road; process question unanswered; outline promised parts not in the plan. | Fixed, then a second pass after the [2026-12-10 audit](../audits/2026-12-10-audit.md), a third round 2026-12-11; uncommitted; tests pass (2026-12-11); live confirmation pending | [2026-12-10-03bc5a6f.md](2026-12-10-03bc5a6f.md) |

## Template

```markdown
# YYYY-MM-DD: live round <session prefix>

| | |
| --- | --- |
| Session | `<prefix>-…` (fixture: `tests/interviewer/fixtures/live_<prefix>.json`) |
| Round | type, minutes, shape, plan parts |
| Candidate | how they spoke and behaved (no personal data) |
| Ended | end reason, seq, how |
| Status | fixed / open; committed or not; tests run or not |

## What the candidate experienced

Plain bullets, with seq numbers. Only what was played (check `spoken` and `heard`).

## Issues, causes, fixes, guards

### I1. <short name> (seq N)

- **Root cause:** file and function; the state that allowed it.
- **Fix:** what changed, by function.
- **Guard:** trace check(s) and test(s) by name.

## What the first diagnosis got wrong

Anything that looked like a cause and was not, so the next reader does not chase it.

## Still unverified

Tests not run, live behaviour not confirmed, DRAFT product text awaiting the owner, rehearsals not run.
```

When you add a record: add its row above, make the fixture and checks ([regression-harness.md](../regression-harness.md#policy)), and update [invariants.md](../invariants.md) and [footguns.md](../footguns.md).
