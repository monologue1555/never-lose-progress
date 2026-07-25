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
- Current milestone and checkpoint are explicit.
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
Verified route to reuse:
Evidence checked:
Evidence freshness:
Known blocker or decision:
```

## End-of-task consistency check

- `CURRENT.md` identifies exactly one current milestone.
- That milestone exists in `ROADMAP.md`.
- A referenced route exists in `ROUTES.md` and has `Status: verified`.
- The newest history entry is not older than the `CURRENT.md` update date.
- Claims of success point to durable evidence.
- No prescriptive next-action or recommendation field is present.
- No secret is present.
- No duplicate or backup authority file was created.

## Reader-first progress report

```markdown
# <Project> current progress

> 🟡 <State the current milestone, evidence boundary, and overall condition in one sentence.>

| Current stage | Progress | Status | Decision gate |
|---|---:|---|---|
| <stage> | <exact count> | 🟡 <current status> | <observable threshold or decision> |

**Completed and locked**

| Locked work | Status | Evidence |
|---|---|---|
| <completed work> | ✅ Completed | <short evidence link or label> |

**Active checkpoint**

| Item | Confirmed fact |
|---|---|
| Environment / scope | <current environment or bounded scope> |
| Last verified progress | <timestamp, exact count, and evidence> |
| Blocker | <none or exact blocker> |
| Decision needed | <none or exact unresolved decision> |

**Roadmap** *(when useful)*

| Milestone | Status | Dependencies | Definition of done |
|---|---|---|---|
| <current milestone> | 🟡 In progress | <recorded dependencies> | <observable completion> |
| <incomplete milestone> | ⬜ Not started | <recorded dependencies> | <observable completion> |

**Continuity records** *(for resume, interruption, or audit reports)*

| Record | Status |
|---|---|
| Current state | ✅ <checkpoint health> |
| Roadmap | ✅ <milestone and decision-gate health> |
| History | ✅ <newest material event health> |
| Verified routes | ✅ <verified route count or applicability> |
```

Use current-turn process, log, or artifact evidence before claiming that work is running. Otherwise report the last confirmed state and timestamp. Use `✅ Completed`, `🟡 In progress`, `🔴 Blocked`, `⬜ Not started`, and `⏸ Deferred` consistently, localizing the words when useful. Keep multi-item progress reports table-based, prefer exact counts over vague percentages, and keep tables to two through four columns. Omit empty optional sections. Report recorded milestones and dependencies without selecting or recommending future work. Do not use bullet or numbered report sections, simulated progress bars, oversized prose blocks, or decorative visuals that duplicate the tables.
