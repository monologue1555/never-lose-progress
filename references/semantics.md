# Continuity semantics

Read this reference when evidence conflicts, a failure or contract change occurs, a completion lock or verified route changes, or a detailed progress report is required.

## Authority and scope

Keep four logical records:

1. Current state — the only live checkpoint, current facts, blockers, and pending decisions.
2. Roadmap — north star, critical path, milestones, gates, and definitions of done.
3. History — append-only material events, failures, and decisions; bounded queries return newest first.
4. Verified routes — dynamically proven reusable procedures.

In eventlog v2, the latest valid `EVENTS.jsonl` record is canonical and contains the complete committed state. `CURRENT.md`, `ROADMAP.md`, and `ROUTES.md` are deterministic views, not competing authorities.

Use this default authority order when sources disagree:

```text
immutable or signed execution evidence
> latest committed event state
> latest material event
> current runtime or protocol
> roadmap
> older history
> chat recollection
```

Report conflicts. Do not rewrite evidence to match a document.

## Status vocabulary

- `completed_locked` — trustworthy evidence exists; do not repeat by default.
- `completed_unbound` — work succeeded but is not bound to the current release or scope.
- `in_progress` — work started and has a known checkpoint; current activity still needs live evidence.
- `blocked` — progress requires a decision or external condition.
- `invalid_run` — execution occurred but cannot be admitted.
- `not_started` — no valid attempt exists.
- `deferred` — intentionally outside the current critical path.

Route states are `candidate`, `verified`, and `deprecated`. A candidate cannot be referenced as the current verified route.

## Evidence and completion locks

- Bind success to a path, hash, receipt, commit, signed result, or other checkable artifact.
- Keep large logs outside continuity records; store a concise claim and evidence reference.
- Do not unlock or repeat `completed_locked` work merely because context was lost.
- Reconsider a lock only when evidence is missing or invalid, its contract changed, or the user explicitly requests a rerun.
- Preserve an unfavorable result when it is valid evidence.
- Never record secrets or sensitive payloads.

## Failure and interruption taxonomy

- Task or capability failure — execution and capture are valid, but the requested result is wrong or incomplete.
- Infrastructure failure — network, permission, provider, storage, environment, or evidence-chain failure.
- Invalid run — execution happened but cannot be trusted or admitted.
- User pause — preserve the last complete atomic boundary without labeling it a failure.
- Contract change — record impact before invalidating prior work.

Do not splice partial results, erase an unfavorable result, invalidate an entire phase because of a local failure, or automatically choose recovery work. Record the affected boundary and unresolved decision, then follow the user's explicit request.

## Verified routes

Verify a route only after real execution produced the expected outputs and passed its checks. A plan, dry run, unit test, or plausible command is not enough.

A verified route records its purpose, scope, prerequisites, canonical sequence, expected outputs, verification, stop conditions, invalidation conditions, and last successful evidence.

When a route fails, preserve the failure, determine whether applicability changed or the implementation regressed, invalidate only the affected scope, and replace the canonical route only after the replacement succeeds.

## Non-prescriptive continuity

The user's current request is the only source of work. Records may contain milestones, dependencies, blockers, and decision gates, but never a selected or recommended next action.

Reject or remove legacy fields named `Next action`, `Next`, `Next atomic action`, or `Resume candidate` during the next material canonical update. Keep advice requested by the user outside continuity records.

## Reporting

Generate a dashboard only from current records and checked evidence. Never persist it as a fifth authority.

- Separate completed-and-locked work from the active checkpoint.
- Use exact counts and timestamps instead of vague percentages.
- Say `running` only with current-turn evidence; otherwise say `Last confirmed <time>`.
- Keep tables to two through four columns and omit empty sections.
- Report incomplete milestones and gates without ranking or recommending them.
- Avoid simulated progress bars, decorative charts, repeated statistics, and oversized prose blocks.
