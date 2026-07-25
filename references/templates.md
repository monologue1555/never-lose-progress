# NLP continuity templates

Use these templates only when a project has no existing authority files. Reuse existing project records instead of creating duplicates.

## Contents

- [Status vocabulary](#status-vocabulary)
- [Current-state template](#project-continuitycurrentmd)
- [Roadmap template](#project-continuityroadmapmd)
- [History template](#project-continuityhistorymd)
- [Verified-route template](#project-continuityroutesmd)
- [Start-of-task baseline](#start-of-task-baseline)
- [End-of-task consistency check](#end-of-task-consistency-check)
- [Reader-first progress report](#reader-first-progress-report)
- [ChatGPT Project-native output](#chatgpt-project-native-output)

## Status vocabulary

Use one of these states consistently:

- `completed_locked` — trustworthy evidence exists; do not repeat by default.
- `completed_unbound` — the capability or work succeeded, but the current release or scope is not bound to that evidence.
- `in_progress` — work has started and has a known checkpoint.
- `blocked` — progress requires a decision or external condition.
- `invalid_run` — an attempt occurred but cannot be admitted.
- `not_started` — no valid attempt exists.
- `deferred` — intentionally outside the current critical path.

## `.project-continuity/CURRENT.md`

```markdown
# Project Current State

Updated: YYYY-MM-DD
Current milestone: M1
Current checkpoint: <last complete atomic boundary>
Verified route: R1

## Outcome

<One sentence describing the current project state.>

## Completion locks

| Item | Status | Evidence |
|---|---|---|
| <work> | completed_locked | <path, receipt, hash, or commit> |

## Current facts

- <Confirmed fact>

## Active blocker

- none

## Next action

<One smallest safe action.>

## Decision needed

- none

## Evidence

- <path or durable identifier>
```

Use `Verified route: none` until a real route has succeeded.

## `.project-continuity/ROADMAP.md`

```markdown
# Project Roadmap

## North star

<The final outcome and claim boundary.>

## Critical path

M0 → M1 → M2

## M0 — Establish project baseline

Status: completed_locked
Dependencies: none
Definition of done:
- Authority files exist.
- Current checkpoint and next action are explicit.
Evidence:
- <path>

## M1 — First deliverable

Status: in_progress
Dependencies: M0
Definition of done:
- <observable completion condition>
Evidence:
- pending

## M2 — Final deliverable

Status: not_started
Dependencies: M1
Definition of done:
- <observable completion condition>
Evidence:
- pending

## Decision gates

| Gate | Needed before | Owner | Status |
|---|---|---|---|
| D1 | M2 | <person> | pending |
```

Every milestone needs an observable definition of done. Do not use vague states such as “almost complete.”

## `.project-continuity/HISTORY.md`

```markdown
# Project History

> Append-only. Add new entries directly below this note, newest first.

## YYYY-MM-DD — <material event>

- Goal: <what was attempted>
- Result: <what actually happened>
- Evidence: <paths, hashes, receipts, or commits>
- Failure or decision: <none, or exact event>
- Actual cost: <time, external calls/tokens/cost, compute>
- Checkpoint: <last complete atomic boundary>
- Next: <one next action>
```

Record material events only. Do not turn ordinary commentary into history entries.

## `.project-continuity/ROUTES.md`

```markdown
# Verified Success Routes

> Record only routes proven by real execution. Plans and dry runs remain candidates.

## R1 — <route purpose>

Status: verified
Applies to: <scope and version>
Prerequisites:
- <condition>

Canonical sequence:
1. <entry point>
2. <action>
3. <verification>

Expected outputs:
- <artifact>

Verification:
- <check>

Stop conditions:
- <condition>

Invalidation conditions:
- <contract or environment change>

Last successful evidence:
- <path, receipt, hash, or commit>
```

Allowed route states are `candidate`, `verified`, and `deprecated`. A `candidate` route cannot be referenced as the verified route in `CURRENT.md`.

## Start-of-task baseline

```markdown
Goal:
Completed and locked:
Current checkpoint:
Current milestone:
Next atomic action:
Verified route to reuse:
Evidence checked:
Known blocker or decision:
```

## End-of-task consistency check

- `CURRENT.md` identifies exactly one current milestone.
- That milestone exists in `ROADMAP.md`.
- A referenced route exists in `ROUTES.md` and has `Status: verified`.
- The newest history entry is not older than the `CURRENT.md` update date.
- Completed items are not listed as the next action.
- Claims of success point to durable evidence.
- No secret is present.
- No duplicate or backup authority file was created.

## Reader-first progress report

```markdown
# <Project> current progress

> 🟡 <State the current milestone and overall condition in one sentence.>

| Current stage | Overall progress | Run state | Blocker / decision |
|---|---:|---|---|
| <stage> | <exact count> | 🟡 In progress | None |

**Workstreams**

| Workstream | Progress | Status | Next entry |
|---|---:|---|---|
| <completed work> | <exact count> | ✅ Completed | Locked; do not repeat |
| <active work> | <exact count> | 🟡 In progress | <next boundary> |
| <future work> | <exact count or scope> | ⬜ Not started | <entry condition> |

**Active checkpoint**

| Item | Current value | Meaning |
|---|---:|---|
| <scope> | <value> | <short interpretation> |
| <remaining work> | <value> | <short interpretation> |

**Roadmap**

| Order | Milestone | Status | Definition of done |
|---:|---|---|---|
| 1 | <next milestone> | 🟡 In progress | <observable completion> |
| 2 | <following milestone> | ⬜ Not started | <entry condition> |
```

Use `✅ Completed`, `🟡 In progress`, `🔴 Blocked`, `⬜ Not started`, and `⏸ Deferred` consistently. Except for the title and one-sentence verdict, keep multi-item progress reports table-based. Prefer exact counts over vague percentages. Keep tables to two through four columns when possible, keep cells short, and split long explanations into rows. Do not use bullet or numbered sections, simulated progress bars, oversized prose blocks, or decorative visuals that duplicate the tables.

## ChatGPT Project-native output

For a copy-ready Project Instructions template, `CURRENT PROJECT STATE` template, producer workflow, freshness rules, and pre-publish checklist, read [project-native.md](project-native.md).

Treat the Project Source as a derived, read-only snapshot. The four local continuity records remain canonical, and Project Sources should contain exactly one live `CURRENT PROJECT STATE`.
