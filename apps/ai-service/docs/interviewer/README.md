# Live interviewer docs

Docs for `app/interviewer/` (Module 03, the live voice interviewer). Read these before you change the module. The short rules for agents are in [`app/interviewer/CLAUDE.md`](../../app/interviewer/CLAUDE.md); the module contract is [`app/interviewer/README.md`](../../app/interviewer/README.md).

## The docs

| Doc | What it holds |
| --- | --- |
| [architecture.md](architecture.md) | How one turn flows, the director loop, who owns which decision, tools by state, failure paths, the conductor's state, what is written to Mongo. |
| [invariants.md](invariants.md) | The rules that must always hold, with the incident behind each, the code that enforces it and the check or test that guards it. |
| [footguns.md](footguns.md) | Traps that have already cost a live round, and what to do instead. |
| [change-checklist.md](change-checklist.md) | Step-by-step checklists for the common changes, with the exact offline commands and the owner-run ones. |
| [regression-harness.md](regression-harness.md) | Trace checks, fixtures, `trace.py`, personas and rehearsals, and the policy that every live defect becomes a check. |
| [tuning.md](tuning.md) | Every setting that shapes live behaviour: default, effect, when to change it, risk, and where deployed values live. |
| [incidents/](incidents/README.md) | One record per live round that went wrong, and a template for the next one. |
| [audits/](audits/2026-12-10-audit.md) | Audits across many stored rounds: what was audited, the data, findings, what was fixed and what was left. First: [2026-12-10](audits/2026-12-10-audit.md) (20 rounds). |

## Which doc do I need?

| I am... | Read |
| --- | --- |
| changing turn-taking (endpointing, interruptions, speech-to-text, the voice) | [tuning.md](tuning.md), then [footguns.md](footguns.md) (dynamic endpointing, deployed values), then the turn-taking checklist in [change-checklist.md](change-checklist.md) |
| adding or changing a tool | [architecture.md](architecture.md) (tools by state), [invariants.md](invariants.md) (rows on tools and moves), the tool checklist in [change-checklist.md](change-checklist.md) |
| changing a prompt, a pack text, a fixed line or an order text | [footguns.md](footguns.md) (prompt-only fixes do not hold), the prompt checklist in [change-checklist.md](change-checklist.md). This text is product IP: draft it and flag it to the owner. |
| looking at a live round that went wrong | [regression-harness.md](regression-harness.md) (run the trace), [incidents/](incidents/README.md) (template), then the defect checklist in [change-checklist.md](change-checklist.md) |
| checking what is still unverified or waiting on the owner | the "Still open" list in [audits/2026-12-10-audit.md](audits/2026-12-10-audit.md#still-open) |
| changing what the director reads, or anything on the cost path | [footguns.md](footguns.md) (cost and caching), the director checklist in [change-checklist.md](change-checklist.md), [tuning.md](tuning.md) |
| tuning a setting | [tuning.md](tuning.md) |
| adding or changing a model (talker, director, fallback) | [footguns.md](footguns.md) (tool use and buried rules), the model checklist in [change-checklist.md](change-checklist.md), [tuning.md](tuning.md) |
| adding a trace check | [regression-harness.md](regression-harness.md), the trace-check checklist in [change-checklist.md](change-checklist.md) |

## Related

- Design spec: `docs/superpowers/specs/2026-10-08-live-interviewer-design.md` (repo root).
- Round packs: [../round-packs.md](../round-packs.md). Evaluation after the round: [../evaluation.md](../evaluation.md).
