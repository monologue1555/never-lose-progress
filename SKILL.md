---
name: never-lose-progress
description: Maintain durable continuity for multi-session research and engineering projects across ChatGPT Work, Codex, project chats, sessions, and context windows. Use when starting, resuming, pausing, handing off, reporting, or finishing material project work; when recovering the current checkpoint, completed-and-locked work, roadmap milestone, verified route, blockers, decisions, evidence, or next atomic action; and when producing or refreshing one CURRENT PROJECT STATE source for ordinary Chat in the same ChatGPT Project. Do not use for one-off questions or edits that do not materially change project state.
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

In a ChatGPT Project, a `CURRENT PROJECT STATE` Project Source is a derived, read-only snapshot of these records for other project chats. It is not a fifth local authority record and must never replace repository evidence or the canonical current-state file.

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

When ordinary Chat cannot access the repository, use the newest valid `CURRENT PROJECT STATE` as the best available current-state summary. Never use a Project Source to overwrite newer repository evidence or local continuity records.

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
Known blocker or decision:
```

Do not recommend rerunning completed work unless evidence is missing or invalid, a relevant contract changed, or the user explicitly requests a rerun.

## Use Project-native continuity mode

Use this mode when material work occurs inside a ChatGPT Project or when the user asks to carry current state across project chats. Material work changes project files, milestone or decision state, verified routes, durable evidence, meaningful external cost, or the checkpoint needed by a later session. Skip this mode for ordinary questions, wording changes, or discussions that do not change project state.

Read [references/project-native.md](references/project-native.md) before configuring Project Instructions or producing a Project Source.

Keep the responsibilities separate:

- **Work or Codex with this Skill** is the producer. Repository evidence and the four logical records remain canonical.
- **Project Sources** are the shared read layer. Keep one live source whose title starts with `CURRENT PROJECT STATE —`.
- **Ordinary Chat** is a consumer. It must be able to use Project Instructions and the latest state source without invoking this Skill, running scripts, or accessing the local repository.

For producer work:

1. Complete the normal start-of-task continuity sync from the repository records.
2. Perform the material task and complete the normal end-of-task continuity update first.
3. Generate the state card only from the updated records and checked evidence, never from chat recollection alone.
4. Include an exact timestamp and timezone, project, current milestone, current checkpoint, verified route, `completed_locked` work, active work, next atomic action, decisions, blockers, evidence, and work not to repeat.
5. Use project-relative paths, commits, receipts, or stable Project Source names. Do not expose absolute local paths, secrets, credentials, private keys, tokens, or raw sensitive payloads.
6. Validate the card with the checklist in `references/project-native.md`.
7. Tell the user to save the new response to the project's sources and remove the previous live state source after the new one is visible. Do not claim either action happened unless it was actually confirmed.

If multiple state sources remain, only the newest valid timestamp is live; treat every older copy as superseded. Keep detailed history in the repository history record or original project chats rather than accumulating state-card versions in Project Sources.

The explicit user request always overrides the card's next atomic action. Report the deviation and its impact instead of silently changing the canonical roadmap.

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
9. When Project-native mode applies, generate a fresh `CURRENT PROJECT STATE` only after steps 1–8 pass.
10. State whether the user still needs to save the new source or remove the superseded one.

Never record secrets, access tokens, passwords, private keys, or sensitive payloads in continuity files.

## Keep records compact

- Update canonical files in place; do not create `backup`, `old`, `final2`, or date-suffixed copies.
- Put only current facts in the current-state file.
- Put event detail in history, not duplicated across every document.
- Keep one canonical route per purpose; history records superseded routes.
- Use stable milestone and route IDs so cross-references survive wording changes.
- Summarize large evidence and link to it instead of copying logs.
- Keep exactly one live `CURRENT PROJECT STATE` in Project Sources; timestamps resolve temporary duplicates.

See [references/templates.md](references/templates.md) for canonical local schemas, status vocabulary, and update examples. See [references/project-native.md](references/project-native.md) for the Project Instructions template, state-card template, lifecycle, and consumer rules.

## Validate a canonical continuity system

For projects initialized by this Skill, run:

```bash
python3 <skill-root>/scripts/check_project_continuity.py --root <project-root>
```

The checker validates required files, current-milestone references, verified-route references, timestamps, required sections, and common secret patterns. Existing projects with custom authority files may use the workflow without adopting the canonical file names.

The checker intentionally validates the canonical local continuity system, not ChatGPT Project Sources. Validate a generated state card with the Project-native pre-publish checklist and resolve any mismatch against the local records before saving it.

## Report progress as a compact dashboard

Optimize user-facing progress reports for scanning.

1. Outside tables, use only the title and a one-sentence verdict. Add at most one short warning below the tables when essential.
2. For any report containing multiple facts, put the overview, workstreams, active checkpoint, roadmap, risks, decisions, and evidence in tables. Do not fall back to bullet or numbered lists for these sections.
3. Use small tables with two to four columns. Keep cells short; split a long explanation into separate rows instead of writing a paragraph inside one cell.
4. Prefer this table sequence:
   - executive snapshot;
   - workstream progress;
   - active checkpoint;
   - next milestones;
   - risks or decisions, only when applicable;
   - evidence links, only when useful.
5. Use status symbols consistently and pair them with text:
   - `✅ Completed`
   - `🟡 In progress`
   - `🔴 Blocked`
   - `⬜ Not started`
   - `⏸ Deferred`
6. Put each exact numerator and denominator in one place, such as `352/418`. Add a percentage only when it improves interpretation.
7. Separate completed-and-locked work from active work so readers can see what must not be repeated.
8. Keep internal IDs, hashes, and paths out of the main tables unless they resolve a dispute. Put essential evidence behind short descriptive links.
9. Clearly label confirmed facts, inferences, and unresolved items when they coexist.

Do not use progress bars, decorative charts, emoji-only labels, repeated statistics, oversized prose sections, or a visualization that adds no information beyond the tables. Use prose instead of a table only when the entire answer is a single fact.

Use this default structure:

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

**Active checkpoint**

| Item | Current value | Meaning |
|---|---:|---|
| <scope> | <value> | <short interpretation> |

**Roadmap**

| Order | Milestone | Status | Definition of done |
|---:|---|---|---|
| 1 | <next milestone> | 🟡 In progress | <observable completion> |
| 2 | <later milestone> | ⬜ Not started | <entry condition> |
```

Prefer information density, visual rhythm, and short cells over decoration.
