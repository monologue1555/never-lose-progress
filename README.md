# Never Lose Progress

`never-lose-progress` is one continuity Skill for long-running research and engineering projects. It keeps durable local project state compact, evidence-bound, and resumable across tasks and context windows.

The Project-native mode also lets ChatGPT Work or Codex produce one `CURRENT PROJECT STATE` source for ordinary Chat in the same ChatGPT Project. Ordinary Chat does not need to invoke the Skill.

## Architecture

```text
Work or Codex
    │
    ├─ current state
    ├─ roadmap
    ├─ append-only history
    └─ verified routes
           │
           ▼
CURRENT PROJECT STATE
    one compact Project Source
           │
           ▼
Ordinary Chat
    reads and reasons from the source
```

The Project Source is a derived read layer, not a fifth local authority record, a repository mirror, or a replacement for evidence.

## What the Skill preserves

- one live checkpoint and next atomic action;
- an evidence-bound `completed_locked` set that should not be repeated by default;
- the current roadmap milestone and observable definition of done;
- verified routes proven by real execution;
- material history, failures, decisions, costs, blockers, and evidence;
- a compact Project-native handoff for other chats when needed.

## Install

### Codex

Ask the built-in installer to install this repository:

```text
Use $skill-installer to install https://github.com/monologue1555/never-lose-progress.
```

For a manual user-scoped installation, place the repository at:

```text
$HOME/.agents/skills/never-lose-progress
```

Codex detects skill changes automatically. Restart Codex if the Skill does not appear.

### ChatGPT desktop and Work

Add the standalone Skill through the ChatGPT desktop Skills interface. In a surface that supports Skills, select it explicitly with `@never-lose-progress`, or let implicit matching use its description.

Standalone skills are available in the ChatGPT desktop app, Codex CLI, and the Codex IDE extension. ChatGPT Work on the web receives reusable skills through supported plugins; this repository deliberately remains a single Skill and adds no MCP server.

## Invocation guidance

Implicit invocation is enabled, but do not depend on it at critical boundaries.

Use the Skill explicitly when:

- starting or resuming material project work;
- recovering after context loss or a failed run;
- changing a milestone, frozen decision, verified route, or durable evidence;
- pausing after a meaningful checkpoint;
- finishing material work and refreshing the Project Source.

Skip it for one-off questions, small wording changes, and discussions that do not change project state.

Typical start:

```text
Use $never-lose-progress to recover the current checkpoint, then continue <task>.
```

Typical finish:

```text
Use $never-lose-progress to update the canonical continuity records and produce a fresh CURRENT PROJECT STATE for this ChatGPT Project.
```

## Local continuity setup

The Skill first reuses a project's existing authority files. Do not create a parallel status system.

When the user has explicitly asked to initialize a project with no continuity system:

```bash
python scripts/init_project_continuity.py --root <project-root>
```

This creates:

```text
.project-continuity/
├── CURRENT.md
├── ROADMAP.md
├── HISTORY.md
└── ROUTES.md
```

Validate the canonical layout with:

```bash
python scripts/check_project_continuity.py --root <project-root>
```

## Project-native setup

1. Create or open a ChatGPT Project.
2. Copy the Project Instructions template from [`references/project-native.md`](references/project-native.md) into Project settings.
3. Keep the essential roadmap, frozen decisions, protocols, and evidence available as project sources only when useful.
4. Run material work in Work or Codex with this Skill.
5. After the local continuity update passes, generate a fresh `CURRENT PROJECT STATE`.
6. Save that response to the project and remove the previous live state source after the new one is visible.
7. Start an ordinary Chat in the same project; it reads the latest state source and loads other sources progressively.

If two state sources temporarily remain, the newest valid timestamp and timezone wins. Older copies are superseded, not parallel truths.

## Security and evidence

- Bind success claims to repository-relative paths, commits, receipts, hashes, or stable Project Source names.
- Never put secrets, credentials, private keys, access tokens, or sensitive payloads in continuity records or Project Sources.
- Do not expose absolute local paths in a Project Source.
- Summarize large logs and datasets; do not copy them into the live state source.
- Report conflicts instead of silently rewriting evidence to match a status document.

## Repository layout

```text
SKILL.md                              Core workflow and trigger rules
agents/openai.yaml                    UI metadata and implicit-invocation policy
references/templates.md               Canonical local record schemas
references/project-native.md          Project Instructions and state-card templates
scripts/init_project_continuity.py    Safe canonical initializer
scripts/check_project_continuity.py   Consistency and secret-pattern checker
```

## Product references

- [Build skills](https://learn.chatgpt.com/docs/build-skills)
- [Projects and chats](https://learn.chatgpt.com/docs/projects)
- [Projects in ChatGPT](https://help.openai.com/en/articles/10169521-projects-in-chatgpt)
