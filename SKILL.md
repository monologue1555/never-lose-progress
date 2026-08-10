---
name: never-lose-progress
description: Sync, recover, audit, report, or checkpoint authoritative local project continuity. Use when a user asks to inspect or report current project progress/status from existing authoritative records; to resume, pause, hand off, or recover an interrupted project; or to preserve a durable state change. Always use it before directly reading `.project-continuity`, even when the accompanying edit is trivial and should not be checkpointed. Also use for explicit continuity initialization. Do not use for isolated work with no continuity request or records, cloud-only status handoffs, or choosing work for the user.
---

# Never Lose Progress

Keep long-running work resumable from verified local state. Use the bundled state engine for canonical records; do not make the model serialize or merge their Markdown directly.

If `.project-continuity` exists and the user asks for project progress, status, resumption, recovery, pause, or handoff, always run this skill's `sync` first. A nearby non-material edit does not suppress the trigger; it only means no checkpoint is needed.

## Select the continuity mode

1. Locate the project root and read its applicable `AGENTS.md`.
2. If `.project-continuity/` contains `EVENTS.jsonl`, use the canonical engine below. Treat `CURRENT.md`, `ROADMAP.md`, and `ROUTES.md` as rebuildable views of that event log.
3. If it instead contains the legacy four-Markdown layout (`CURRENT.md`, `ROADMAP.md`, `HISTORY.md`, and `ROUTES.md`), `sync` and `check` remain read-only compatible. Read [references/migration.md](references/migration.md); never checkpoint it until the user authorizes `migrate --apply`.
4. If project instructions declare other authority files, reuse them and do not create a parallel system. Read [references/migration.md](references/migration.md) before changing their format.
5. If no continuity system exists, initialize one only when the user explicitly asks:

```bash
python <skill-root>/scripts/continuity.py init --root <project-root>
```

The initializer refuses to overwrite an existing or likely custom authority system.

## Start with one sync

Run:

```bash
python <skill-root>/scripts/continuity.py sync --root <project-root>
```

If the user explicitly forbids all file changes, add `--read-only`. It reads canonical state and reports `recovery_required` issues without truncating the event log or rebuilding views. Otherwise use normal `sync` so interrupted writes recover automatically.

Treat the returned snapshot and revision as the continuity baseline. It already includes the current milestone, checkpoint, roadmap structure, completion locks, latest material event, relevant verified route, blockers, decisions, and record health. It also truncates an incomplete event tail and rebuilds missing or stale views. Do not read canonical files again unless `sync` reports a conflict or the task requires an audit.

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

Then let the engine validate the complete candidate state, append one checksummed event as the commit point, and refresh every affected view:

```bash
python <skill-root>/scripts/continuity.py checkpoint --root <project-root>
```

Feed exactly one JSON object on stdin. Prefer stdin over shell-quoted JSON. Do not edit the event log or its views directly. A revision conflict requires a new `sync`; an `already_applied` response is a successful idempotent retry.

Read [references/protocol.md](references/protocol.md) only when updating facts, completion locks, milestone or roadmap structure, blockers, decisions, costs, or verified routes; when supplying an explicit transaction ID; or when a command fails.

## Preserve the continuity contract

- Keep four logical records: current state, roadmap, material history, and verified routes. `EVENTS.jsonl` is canonical; the three Markdown views are derived. Do not persist a fifth status summary.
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

Use `check --deep` only for a full revision-chain audit; ordinary `sync`, `check`, and bounded history reads inspect the tail. Read recent material events without scanning the full log:

```bash
python <skill-root>/scripts/continuity.py history --limit 20 --root <project-root>
```

For ordinary requests to report or tell the current status, answer directly from `sync`. Generate a full Markdown dashboard only when the user explicitly requests a dashboard or detailed Markdown report:

```bash
python <skill-root>/scripts/continuity.py report --root <project-root>
```

The report is rendered to stdout and is never stored as another authority file.

The legacy `init_project_continuity.py` and `check_project_continuity.py` entry points remain compatible wrappers around the unified engine.
