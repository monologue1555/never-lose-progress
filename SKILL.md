---
name: never-lose-progress
description: Maintain durable local continuity for multi-session research and engineering projects through project files and execution evidence. Use when starting, resuming, pausing, handing off, reporting, or finishing material work; when recovering the current checkpoint, completed-and-locked work, roadmap milestone, verified route, blockers, decisions, costs, evidence, or next atomic action; when the user asks for an evidence-backed progress dashboard; and after context loss, a failed run, or a stale progress report. Do not use for one-off questions or edits that do not materially change project state, and do not create cloud project sources or remote status handoffs.
---

# NLP — Never Lose Progress

Keep a long-running project resumable without loading its entire history. Treat project files and execution evidence as durable memory; never rely on chat history alone.

## Core contract

Maintain four logical records:

1. **Current state** — the only live checkpoint and next action.
2. **Roadmap** — the north star, critical path, milestones, decision gates, and definitions of done.
3. **History** — an append-only account of material progress, failures, and decisions, newest first.
4. **Verified routes** — procedures that have succeeded dynamically and may be reused under stated conditions.

Keep stable collaboration rules in `AGENTS.md`, not in the live records. Never embed project-specific progress in this Skill.

## Keep continuity local

Operate on the project filesystem or repository only.

- Keep the four logical records as the complete continuity system; do not create a fifth status authority.
- Render progress dashboards from the current records and checked evidence instead of persisting a separate summary file.
- Do not create, upload, refresh, or instruct the user to maintain cloud project sources or remote handoff artifacts.
- Treat version control as evidence and history, not as a requirement to publish or synchronize the records.

## Discover the project's authority files

Before reading broadly:

1. Locate the project root and read its applicable `AGENTS.md`.
2. Look for the project index or authority map declared by `AGENTS.md` or the repository documentation.
3. Identify existing files serving the four logical roles.
4. Reuse existing files and section names. Do not create parallel status, history, roadmap, or route documents.
5. If the project has no continuity system, ask before initialization unless the user already asked to create one. Then run:

Resolve `<skill-root>` as the directory containing this `SKILL.md`, then run:

```bash
python3 <skill-root>/scripts/init_project_continuity.py --root <project-root>
```

The initializer refuses to overwrite files or create a second system when likely authority files already exist.

When sources disagree, use this default authority order:

```text
immutable or signed execution evidence
> current state
> latest history entry
> current runtime/protocol
> roadmap
> older history
> chat recollection
```

Report any conflict; do not silently rewrite evidence to match a document.

## Start every project task with a continuity sync

Use progressive disclosure:

### Level 1 — always read

- applicable `AGENTS.md`;
- the current-state file;
- only the newest relevant history entry;
- the current milestone in the roadmap;
- the verified route relevant to this task;
- the project index, when present.

### Level 2 — read when needed

- direct evidence for the current checkpoint;
- the exact implementation, configuration, or protocol section involved;
- recent version-control status and nearby commits.

### Level 3 — audit only

Search older history, archived releases, or large logs only when current sources conflict, evidence is missing, or the user explicitly requests an audit.

Before acting, form this baseline:

```text
Goal:
Completed and locked:
Current checkpoint:
Current milestone:
Next atomic action:
Verified route to reuse:
Evidence checked:
Evidence freshness:
Known blocker or decision:
```

Do not recommend rerunning completed work unless evidence is missing or invalid, a relevant contract changed, or the user explicitly requests a rerun.

Before calling a run, process, or experiment active, check a live process, current log, or newly updated artifact during the current turn. Otherwise report the last confirmed state and its timestamp instead of saying it is currently running.

## Map work to the roadmap

Before changing files or starting an external run:

1. Map the request to one current milestone.
2. State the nearest definition of done.
3. Identify the smallest safe next action.
4. Identify user decision gates.
5. Estimate:
   - elapsed time;
   - assistant token range when useful;
   - external model calls, tokens, and cost;
   - compute or server time;
   - worst-case stop point and repeated cost after failure.

Do not expand the roadmap merely because a cleaner architecture is possible. Favor progress on the critical path.

## Reuse verified routes

Mark a route `verified` only after a real execution produced its expected outputs and passed its checks. A plan, dry run, unit test, or plausible command is not a verified route.

Each verified route must state:

- route ID and purpose;
- applicability and prerequisites;
- canonical environment, entry point, and order;
- expected outputs and evidence;
- verification steps;
- stop conditions;
- invalidation conditions;
- last successful checkpoint.

If a verified route fails:

1. Preserve the failure evidence.
2. Determine whether the route's applicability changed or the implementation regressed.
3. Invalidate only the affected scope.
4. Keep the historical success fact; update the canonical route only after the replacement succeeds.

Do not create new environments, versions, aliases, or alternative routes while a valid canonical route remains available.

## Handle interruption and failure

Classify the event before choosing a recovery action:

- **Task/capability failure** — execution and capture are valid, but the task result is wrong or incomplete. Preserve it as a result when the study or project treats such failure as evidence.
- **Infrastructure failure** — network, permissions, provider, storage, environment, or evidence-chain failure. Stop new work and repair the smallest affected boundary.
- **Invalid run** — execution occurred but cannot be trusted or admitted. Preserve it with the reason.
- **User pause** — save the last complete atomic checkpoint; do not label it a failure.
- **Contract change** — perform impact analysis before invalidating previous work.

Resume from the last complete atomic boundary. Never splice partial results, erase an unfavorable result, or reset an entire phase because of a local failure without evidence that the entire phase was affected.

When a new unclassified failure requires changing rules, scope, interfaces, or evaluation, stop and ask the user. Provide the facts, impact, options, and expected costs.

## End every material task with a continuity update

Before reporting completion:

1. Update the current-state file in place.
2. Add one newest-first history entry for material progress, failure, or user decision.
3. Update the roadmap only if milestone status, timing, or critical path changed.
4. Update a verified route only when a real successful route was established or its applicability changed.
5. Bind claims to evidence paths, hashes, receipts, commits, or other checkable artifacts.
6. Record actual elapsed time, external calls/tokens/cost, and compute time when available. Say when a metric cannot be measured.
7. Check that the four logical records agree.
8. Commit the work locally when project rules require it; do not include unrelated changes.
9. When reporting progress, render the dashboard from the updated records and evidence; do not save another status document.

Never record secrets, access tokens, passwords, private keys, or sensitive payloads in continuity files.

## Keep records compact

- Update canonical files in place; do not create `backup`, `old`, `final2`, or date-suffixed copies.
- Put only current facts in the current-state file.
- Put event detail in history, not duplicated across every document.
- Keep one canonical route per purpose; history records superseded routes.
- Use stable milestone and route IDs so cross-references survive wording changes.
- Summarize large evidence and link to it instead of copying logs.

See [references/templates.md](references/templates.md) for canonical schemas, status vocabulary, and update examples.

## Validate a canonical continuity system

For projects initialized by this Skill, run:

```bash
python3 <skill-root>/scripts/check_project_continuity.py --root <project-root>
```

The checker validates required files, current-milestone references, verified-route references, timestamps, required sections, and common secret patterns. Existing projects with custom authority files may use the workflow without adopting the canonical file names.

## Report progress as a compact dashboard

Optimize progress reports for rapid scanning and reliable resumption.

1. Outside tables, use only the title, one evidence-bounded verdict, and at most one final resume sentence.
2. For a full progress report, prefer this order:
   - executive snapshot;
   - completed-and-locked work;
   - active checkpoint;
   - roadmap or decision gates, when useful;
   - continuity-record health, for resume, interruption, or audit reports.
3. Use small tables with two to four columns. Keep cells short and split dense explanations into separate rows.
4. In the executive snapshot, show the current stage, one exact progress measure, current status, and the next decision gate.
5. Separate `completed_locked` work from active work and bind each locked claim to concise evidence.
6. In the active checkpoint, state the environment or scope, last verified progress with timestamp, next atomic action, and blocker.
7. Say `In progress` or `running` only when current-turn evidence confirms activity. Otherwise say `Last confirmed <time>` or `awaiting verification`.
8. Use status symbols consistently and pair them with short text in the user's language:
   - `✅ Completed`
   - `🟡 In progress`
   - `🔴 Blocked`
   - `⬜ Not started`
   - `⏸ Deferred`
9. Put an exact numerator and denominator in one place, such as `100/200 epochs`. Add a percentage only when it improves interpretation.
10. Link essential evidence with short descriptive labels. Keep hashes and internal paths out of the main tables unless they resolve a dispute.
11. Label confirmed facts, inferences, stale observations, and unresolved decisions when they coexist.
12. Omit empty sections. Use prose instead of a dashboard when the answer is only one fact.

Do not use simulated progress bars, decorative charts, emoji-only labels, repeated statistics, oversized prose blocks, or visualizations that duplicate the tables.

Use this default structure:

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
| Next atomic action | <one smallest safe action> |
| Blocker | <none or exact blocker> |

**Roadmap** *(when useful)*

| Order | Milestone | Status | Definition of done |
|---:|---|---|---|
| 1 | <next milestone> | 🟡 In progress | <observable completion> |
| 2 | <later milestone> | ⬜ Not started | <entry condition> |

**Continuity records** *(for resume, interruption, or audit reports)*

| Record | Status |
|---|---|
| Current state | ✅ <checkpoint health> |
| Roadmap | ✅ <milestone and decision-gate health> |
| History | ✅ <newest material event health> |
| Verified routes | ✅ <verified route count or applicability> |
```

Finish with at most one sentence naming the exact boundary from which later work should resume. Prefer information density, evidence freshness, and short cells over decoration.
