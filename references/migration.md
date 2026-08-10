# Compatibility and migration

Read this reference when canonical files are absent, incomplete, customized, or conflict with another declared project authority.

## Canonical layouts

New projects use eventlog v2:

```text
.project-continuity/EVENTS.jsonl   # canonical commit log and material history
.project-continuity/CURRENT.md     # derived view
.project-continuity/ROADMAP.md     # derived view
.project-continuity/ROUTES.md      # derived view
```

Legacy projects may still use markdown v1:

```text
.project-continuity/CURRENT.md
.project-continuity/ROADMAP.md
.project-continuity/HISTORY.md
.project-continuity/ROUTES.md
```

`sync`, `check`, and `report` can read markdown v1. Checkpointing is refused until an explicit migration prevents two writable authority formats.

The old initializer and checker script names remain compatible wrappers.

## Explicit v1 to v2 migration

First inspect the migration without writing:

```text
python <skill-root>/scripts/continuity.py migrate --root <project-root>
```

After the user authorizes the format change, apply it:

```text
python <skill-root>/scripts/continuity.py migrate --apply --root <project-root>
```

The engine validates the four legacy files, preserves their history as chronological event records, appends a migration event with the complete current state, atomically publishes `EVENTS.jsonl`, rebuilds the three views, and removes `HISTORY.md`. Deprecated next-action fields are ignored as prescriptions and are not carried into v2 state.

The event log is the migration commit point. If termination occurs after it appears, `sync` can rebuild missing or stale views. A leftover `HISTORY.md` is no longer authoritative; rerun `migrate --apply` to finish that cleanup.

Before applying in a project without version control, copy the complete `.project-continuity/` directory. To roll back, restore all four v1 files from one pre-migration snapshot and remove `EVENTS.jsonl` as the same recovery operation. Never mix files from different revisions.

## Existing custom authority files

If `AGENTS.md`, a project index, or repository documentation declares other status, roadmap, history, or route files:

1. Treat those files as authoritative.
2. Do not run canonical initialization.
3. Do not create `.project-continuity/` as a parallel system.
4. Follow the project's existing update and validation rules.
5. Ask before changing the authority format or location.

The initializer also refuses to create canonical records when likely root-level Markdown authority files already exist.

## Incomplete directories

An eventlog-v2 directory with a valid `EVENTS.jsonl` is recoverable even if a derived view is absent; run `sync` to rebuild it.

If no valid event log exists and the required markdown-v1 files are incomplete, unsafe, oversized, or invalid UTF-8, do not fill gaps automatically. Report the exact validation failure and preserve the directory for inspection.

## Deprecated prescriptive fields

Do not follow legacy fields named `Next action`, `Next`, `Next atomic action`, or `Resume candidate`. The migration preserves factual state and history but drops those prescriptions. V2 views cannot retain them because each `sync` deterministically rebuilds the views from structured state.
