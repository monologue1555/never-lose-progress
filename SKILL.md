---
name: never-lose-progress
description: Maintain verified local continuity for long-running, multi-session research and engineering projects. Use when resuming, pausing, handing off, auditing, reporting, or materially changing a project that already has canonical `.project-continuity` records; when the user explicitly asks to initialize continuity; after context loss, a material failure, or a stale progress report; and when completed-and-locked work, checkpoints, milestones, blockers, decisions, evidence, costs, or verified routes materially change. Do not use for one-off questions or edits, ordinary work with no durable project-state change, cloud status handoffs, or choosing work for the user.
---

# Never Lose Progress

Keep long-running work resumable from verified local state. Use the bundled state engine for canonical records; do not make the model serialize or merge their Markdown directly.

## Select the continuity mode

1. Locate the project root and read its applicable `AGENTS.md`.
2. If `.project-continuity/` contains `CURRENT.md`, `ROADMAP.md`, `HISTORY.md`, and `ROUTES.md`, use the canonical engine below.
3. If project instructions declare other authority files, reuse them and do not create a parallel system. Read [references/migration.md](references/migration.md) before changing their format.
4. If no continuity system exists, initialize one only when the user explicitly asks:

```bash
python <skill-root>/scripts/continuity.py init --root <project-root>
```

The initializer refuses to overwrite an existing or likely custom authority system.

## Start with one sync

Run:

```bash
python <skill-root>/scripts/continuity.py sync --root <project-root>
```

Treat the returned snapshot and revision as the continuity baseline. It already includes the current milestone, checkpoint, completion locks, latest material event, relevant verified route, blockers, decisions, and record health. Do not read all four canonical files again unless `sync` reports a conflict or the task requires an audit.

Check direct execution evidence when a claim affects the current request. Call work `running` or `in progress` only when current-turn process, log, or artifact evidence confirms activity; otherwise report the last confirmed timestamp.

Do not rerun `completed_locked` work unless its evidence is missing or invalid, a relevant contract changed, or the user explicitly requests it.

## Checkpoint only material changes

Submit a checkpoint only when at least one durable project fact changes:

- an atomic checkpoint or milestone boundary is crossed;
- completion evidence or a completion lock changes;
- a blocker, pending decision, failure classification, pause, or contract impact changes;
- a verified route is established, invalidated, or changes applicability;
- material cost or execution evidence must survive the current session.

Do not checkpoint ordinary edits, commentary, plans, speculative conclusions, or a command attempt that creates no durable project-state change.

For a common material change, submit one minimal JSON transaction with the revision returned by `sync`:

```json
{"base_revision":"sha256:...","goal":"what was attempted","result":"what happened","checkpoint":"last complete boundary","evidence":["path or durable ID"]}
```

Then let the engine update and validate every affected record:

```bash
python <skill-root>/scripts/continuity.py checkpoint --root <project-root>
```

Feed exactly one JSON object on stdin. Prefer stdin over shell-quoted JSON. Do not edit canonical continuity files directly. A revision conflict requires a new `sync`; an `already_applied` response is a successful idempotent retry.

Read [references/protocol.md](references/protocol.md) only when updating facts, completion locks, milestone status, blockers, decisions, costs, or verified routes; when supplying an explicit transaction ID; or when a command fails.

## Preserve the continuity contract

- Keep four logical records: current state, roadmap, material history, and verified routes. Do not persist a fifth status summary.
- Record verified facts only. Bind material success claims to paths, hashes, receipts, commits, or other checkable evidence.
- Keep records non-prescriptive. The user's explicit request selects work; continuity records never store or recommend a next action.
- Preserve unfavorable results, invalid runs, and infrastructure failures at their last complete atomic boundary.
- Mark a route `verified` only after a real execution produced its expected output and passed its checks.
- Never store secrets, access tokens, passwords, private keys, or sensitive payloads.
- Keep stable collaboration rules in `AGENTS.md`, not in continuity records.

Read [references/semantics.md](references/semantics.md) when classifying failures, changing completion locks or routes, handling a contract change, resolving conflicting evidence, or rendering a detailed progress report.

## Validate and report

Run a structural check when auditing records or investigating a failed checkpoint:

```bash
python <skill-root>/scripts/continuity.py check --root <project-root>
```

Generate a full Markdown dashboard only when the user requests a progress report:

```bash
python <skill-root>/scripts/continuity.py report --root <project-root>
```

The report is rendered to stdout and is never stored as another authority file. For a simple state question, answer directly from `sync` and checked evidence.

The legacy `init_project_continuity.py` and `check_project_continuity.py` entry points remain compatible wrappers around the unified engine.
