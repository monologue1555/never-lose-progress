# Continuity engine protocol

Read this reference before submitting a non-trivial checkpoint or when a continuity command fails.

## Commands

Resolve `<skill-root>` as the directory containing `SKILL.md`.

```text
python <skill-root>/scripts/continuity.py init       --root <project-root>
python <skill-root>/scripts/continuity.py sync       [--read-only] --root <project-root>
python <skill-root>/scripts/continuity.py checkpoint --root <project-root>
python <skill-root>/scripts/continuity.py history    --limit 20 --root <project-root>
python <skill-root>/scripts/continuity.py check      [--deep] --root <project-root>
python <skill-root>/scripts/continuity.py migrate    [--apply] --root <project-root>
python <skill-root>/scripts/continuity.py report     --root <project-root>
```

JSON commands accept `--pretty` for human inspection. `report` writes Markdown to stdout. `checkpoint` reads exactly one JSON object from stdin; use `--transaction` only when argument quoting is known to be safe.

Exit code `0` means success, including `already_applied`. Exit code `2` means the engine refused the operation and returned a structured error.

## Storage and commit model

The v2 authority is `.project-continuity/EVENTS.jsonl`. `CURRENT.md`, `ROADMAP.md`, and `ROUTES.md` are deterministic derived views.

Every checkpoint is prepared and validated in memory, then appended as one checksummed JSONL record containing the complete resulting state. A flushed event ending in a newline is the commit point. View replacement happens afterward:

- termination before a complete valid event leaves the previous state authoritative; the next `sync` truncates the incomplete tail;
- termination after the event commit leaves the new state authoritative; the next `sync` rebuilds every missing or stale view;
- retrying the same transaction is idempotent, including after later events; a delayed retry may require an exceptional full-log lookup;
- normal `sync`, `check`, and bounded `history` reads inspect only the log tail. `check --deep` scans checksums, sequences, and the complete revision chain.

Normal `sync` performs recovery. `sync --read-only` never truncates the log or replaces a view; it returns canonical state together with `recovery_required`, `recovery_issues`, and warnings when repair is pending.

## Sync result

The common result contains:

```json
{
  "status": "ok",
  "format": "eventlog-v2",
  "revision": "sha256:...",
  "updated": "2026-08-10",
  "milestone": {
    "id": "M1",
    "status": "in_progress",
    "dependencies": ["M0"],
    "definition_of_done": ["Observable condition"],
    "evidence": ["pending"]
  },
  "roadmap": {
    "north_star": "Verified outcome",
    "critical_path": ["M0", "M1"],
    "decision_gates": [],
    "milestone_count": 2
  },
  "checkpoint": "baseline verified",
  "verified_route": null,
  "completion_locks": [],
  "blocker": null,
  "decision": null,
  "latest_event": {},
  "evidence": [],
  "record_health": {},
  "read_only": false,
  "recovery_required": false,
  "recovery_issues": [],
  "recovered_views": [],
  "recovered_log_tail": false,
  "warnings": []
}
```

Pass `revision` unchanged as `base_revision` in the next checkpoint. Do not infer current activity from milestone status alone.

## Checkpoint transaction

Required fields:

| Field | Meaning |
|---|---|
| `base_revision` | Exact revision returned by the latest `sync` |
| `goal` | What the material event attempted |
| `result` | What actually happened |
| `checkpoint` | Last complete atomic boundary after the event |

Optional fields:

| Field | Effect |
|---|---|
| `transaction_id` | Stable retry key; otherwise the engine hashes the semantic payload |
| `history_title` | Short event title; defaults to `checkpoint` |
| `outcome` | Replaces current outcome; defaults to `result` |
| `milestone` | Changes the current milestone; it may be added by the same transaction |
| `verified_route` | Selects an existing verified route or `none` |
| `evidence` | Event evidence and replacement current evidence |
| `cost` | String or JSON object of measured cost; defaults to `not measured` |
| `failure_or_decision` | Exact failure or user decision preserved in history |
| `facts_add`, `facts_remove` | Add unique facts or remove exact stale facts |
| `blocker`, `decision` | Replace the value; `null` clears it |
| `completion_locks` | Upsert completion-lock rows by item |
| `milestone_updates` | Update status and optional evidence of existing milestones |
| `roadmap` | Transactionally change roadmap structure |
| `route_updates` | Upsert complete structured route definitions |

Unknown fields, multiline scalar values, invalid statuses, secret-like values, stale revisions, duplicate operations, and an inconsistent final state are rejected before an event is committed.

## Nested updates

Each `completion_locks` item requires `item`, `status`, and `evidence`.

Each `milestone_updates` item requires `id` and `status`; `evidence` is optional. It never creates a milestone.

The `roadmap` object supports:

```json
{
  "north_star": "Deliver a verified continuity release.",
  "critical_path": ["M0", "M1", "M2"],
  "milestone_upserts": [
    {
      "id": "M2",
      "title": "Forward-test the release",
      "status": "in_progress",
      "dependencies": ["M1"],
      "definition_of_done": ["Blind agents pass the scenarios."],
      "evidence": ["pending"]
    }
  ],
  "milestone_remove": [],
  "decision_gate_upserts": [
    {"id": "D2", "needed_before": "M2", "owner": "project owner", "status": "pending"}
  ],
  "decision_gate_remove": ["D1"]
}
```

All roadmap operations form one candidate state and either commit together or do not commit. Existing milestones and gates may be partially upserted. A new milestone requires `id`, `title`, `status`, `dependencies`, `definition_of_done`, and `evidence`; a new gate requires all four gate fields. An ID cannot be both removed and upserted, or appear in both `milestone_updates` and structural roadmap operations. Removing a milestone also requires the same transaction to repair every current-milestone, dependency, critical-path, and decision-gate reference.

Each `route_updates` item is a complete replacement or addition and requires:

```text
id, title, status, applies_to, prerequisites, canonical_sequence,
expected_outputs, verification, stop_conditions,
invalidation_conditions, last_successful_evidence
```

List-valued fields must be JSON arrays of one-line strings. A `verified` route requires non-empty sequence, outputs, verification, stop conditions, invalidation conditions, and last-successful evidence.

## Checkpoint results

`applied` means the event was durably committed and the listed views were refreshed:

```json
{"status":"applied","transaction_id":"sha256:...","revision":"sha256:...","changed":["EVENTS.jsonl","CURRENT.md","ROADMAP.md"]}
```

`already_applied` is a successful idempotent retry. Do not append another event.

A `revision conflict` means another transaction committed after `sync`. Run `sync` again, reconsider the delta, and submit a new transaction only if it remains material.

## Compatibility

Legacy `markdown-v1` projects remain readable by `sync`, `check`, and `report`, but are write-locked. Run `migrate` for a dry-run and use `migrate --apply` only with explicit authorization. See [migration.md](migration.md).

`init_project_continuity.py` delegates to `continuity.py init`; `check_project_continuity.py` delegates to `continuity.py check`.
