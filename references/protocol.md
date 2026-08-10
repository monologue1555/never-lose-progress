# Continuity engine protocol

Read this reference before submitting a checkpoint or when a continuity command fails.

## Contents

- [Commands](#commands)
- [Sync result](#sync-result)
- [Checkpoint transaction](#checkpoint-transaction)
- [Nested updates](#nested-updates)
- [Checkpoint results](#checkpoint-results)
- [Compatibility](#compatibility)

## Commands

Resolve `<skill-root>` as the directory containing `SKILL.md`.

```text
python <skill-root>/scripts/continuity.py init       --root <project-root>
python <skill-root>/scripts/continuity.py sync       --root <project-root>
python <skill-root>/scripts/continuity.py checkpoint --root <project-root>
python <skill-root>/scripts/continuity.py check      --root <project-root>
python <skill-root>/scripts/continuity.py report     --root <project-root>
```

`init`, `sync`, `checkpoint`, and `check` return compact JSON. Add `--pretty` only for human inspection. `report` writes Markdown to stdout.

`checkpoint` reads one JSON object from stdin. `--transaction '<json>'` is available when the caller can guarantee safe argument quoting, but stdin is preferred.

Exit code `0` means success, including `already_applied`. Exit code `2` means the command refused the operation and returned a structured error.

## Sync result

The common result contains:

```json
{
  "status": "ok",
  "format": "markdown-v1",
  "revision": "sha256:...",
  "updated": "2026-08-10",
  "milestone": {
    "id": "M1",
    "status": "in_progress",
    "dependencies": "M0",
    "definition_of_done": ["Observable condition"],
    "evidence": ["pending"]
  },
  "checkpoint": "baseline verified",
  "verified_route": null,
  "completion_locks": [],
  "blocker": null,
  "decision": null,
  "latest_event": {},
  "evidence": [],
  "record_health": {},
  "warnings": []
}
```

Pass `revision` unchanged as `base_revision` in the next checkpoint. Do not infer current activity from the milestone status alone.

Legacy next-action fields appear as `cleanup required` warnings so the factual baseline remains resumable. The next successful material checkpoint removes those deprecated fields; `check` continues to report them as invalid until cleanup succeeds.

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
| `history_title` | Short history heading; defaults to `checkpoint` |
| `outcome` | Replaces the current-state outcome; defaults to `result` |
| `milestone` | Changes the current milestone; it must already exist |
| `verified_route` | Changes the current route to an existing verified route or `none` |
| `evidence` | Event evidence and replacement for the current evidence section |
| `cost` | String or JSON object of measured cost; defaults to `not measured` |
| `failure_or_decision` | Exact failure or user decision recorded in history |
| `facts_add` | Adds unique current facts |
| `facts_remove` | Removes exact matching stale current facts |
| `blocker` | Replaces the active blocker; `null` clears it |
| `decision` | Replaces the pending decision; `null` clears it |
| `completion_locks` | Upserts completion-lock rows by item |
| `milestone_updates` | Updates statuses and evidence of existing milestones |
| `route_updates` | Upserts complete structured route definitions |

Common example:

```json
{
  "base_revision": "sha256:...",
  "goal": "Verify the evaluation output",
  "result": "Evaluation passed the recorded checks",
  "checkpoint": "evaluation verified",
  "evidence": ["results/run17/metrics.json"],
  "cost": {"elapsed_seconds": 83},
  "facts_add": ["Run 17 passed evaluation."],
  "blocker": null,
  "decision": null,
  "completion_locks": [
    {
      "item": "Run 17 evaluation",
      "status": "completed_locked",
      "evidence": "results/run17/metrics.json"
    }
  ],
  "milestone_updates": [
    {
      "id": "M3",
      "status": "completed_locked",
      "evidence": ["results/run17/metrics.json"]
    }
  ]
}
```

Unknown fields, multiline scalar values, invalid statuses, secret-like values, stale revisions, and structurally inconsistent updates are rejected before canonical files are replaced.

## Nested updates

Each `completion_locks` item requires `item`, `status`, and `evidence`.

Each `milestone_updates` item requires `id` and `status`; `evidence` is optional. P0 updates existing milestones only. Structural roadmap changes remain governed by the project's existing authority process until a later transactional schema supports them.

Each `route_updates` item is a complete replacement or addition and requires:

```text
id, title, status, applies_to, prerequisites, canonical_sequence,
expected_outputs, verification, stop_conditions,
invalidation_conditions, last_successful_evidence
```

List-valued fields must be JSON arrays of one-line strings. A `verified` route requires non-empty sequence, outputs, verification, stop conditions, invalidation conditions, and last-successful evidence.

## Checkpoint results

`applied` means all candidate records passed validation and every reported file was replaced:

```json
{"status":"applied","transaction_id":"sha256:...","revision":"sha256:...","changed":["CURRENT.md","HISTORY.md"]}
```

`already_applied` means the same transaction exists in history. Treat it as success; do not append another event.

A `revision conflict` means another writer changed the records after `sync`. Run `sync` again, reconsider the delta against the new state, and submit a new transaction only if it is still material.

The P0 Markdown backend serializes writers with an operating-system file lock and atomically replaces each changed file. Cross-file crash recovery remains a v2 event-log concern; always run `check` after an interrupted checkpoint process.

## Compatibility

The canonical backend continues to use:

```text
.project-continuity/CURRENT.md
.project-continuity/ROADMAP.md
.project-continuity/HISTORY.md
.project-continuity/ROUTES.md
```

`init_project_continuity.py` delegates to `continuity.py init`; `check_project_continuity.py` delegates to `continuity.py check`.
