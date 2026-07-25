# Project-native continuity

Use this protocol to share a compact project checkpoint from ChatGPT Work or Codex with ordinary Chat in the same ChatGPT Project. The ordinary Chat consumer does not need this Skill.

## Contents

- [Responsibility model](#responsibility-model)
- [Authority and freshness](#authority-and-freshness)
- [Project Instructions template](#project-instructions-template)
- [Producer workflow](#producer-workflow)
- [CURRENT PROJECT STATE template](#current-project-state-template)
- [Save and replace the live source](#save-and-replace-the-live-source)
- [Pre-publish checklist](#pre-publish-checklist)

## Responsibility model

| Layer | Responsibility | Must not do |
|---|---|---|
| Work or Codex with the Skill | Maintain local continuity records, verify evidence, and produce the state card | Treat chat recollection as project truth |
| Project Source | Share one compact, current, read-only snapshot across project chats | Become a second history log or local file mirror |
| Ordinary Chat | Read the latest state source and reason from it | Depend on the Skill, claim local writes, or claim scripts ran |

The four local logical records remain the canonical state system. A state card is derived output for a consumer that may not have repository access.

## Authority and freshness

For a producer with repository access, keep the Skill's normal authority order:

```text
immutable or signed execution evidence
> current state
> latest history entry
> current runtime or protocol
> roadmap
> older history
> chat recollection
```

For ordinary Chat without repository access, use:

```text
direct evidence available in the project
> newest valid CURRENT PROJECT STATE
> frozen decisions or current protocol sources
> roadmap and other current project sources
> older state sources
> chat recollection
```

A state source is valid only when its timestamp and timezone are explicit, its current milestone and checkpoint are present, and it does not conflict with stronger evidence available to the consumer. Report conflicts instead of merging them silently.

## Project Instructions template

Copy the following text into the ChatGPT Project's instructions:

```text
This project uses a Project-native continuity protocol.

Before answering about project status, prior work, next steps, decisions, or material project changes:

1. Read the newest valid Project Source whose title begins "CURRENT PROJECT STATE —". If several exist, use the latest explicit timestamp and timezone; treat earlier copies as superseded.
2. Treat "Completed and locked" and "Do not repeat" as non-repeatable unless evidence is missing or invalid, a relevant contract changed, or the user explicitly requests a rerun.
3. Use "Next atomic action" as the default entry point. The user's explicit request always wins; explain any resulting roadmap deviation.
4. Load other sources progressively: first the state source, then only the relevant roadmap, frozen decision, protocol, or evidence source. Do not load all history by default.
5. Use this authority order when repository records are unavailable:
   direct evidence > newest valid CURRENT PROJECT STATE > frozen decisions/current protocol > roadmap and other current sources > older state sources > chat recollection.
6. Report source conflicts and stale state explicitly. Do not silently combine incompatible claims.
7. Distinguish confirmed facts, inferences, and unresolved decisions.
8. Never expose or reproduce secrets, tokens, credentials, private keys, or sensitive payloads.

In Work or Codex environments where never-lose-progress is available, use it for material project work, update the canonical local continuity records first, and then refresh CURRENT PROJECT STATE.

In ordinary Chat, do not require the Skill, do not claim continuity scripts ran, and do not claim local project files were changed. Use the latest state source as a read-only baseline and state any access limitation.
```

## Producer workflow

1. Recover the local checkpoint with the normal Level 1 reading sequence.
2. Confirm the current milestone, completion locks, relevant verified route, blockers, decisions, and evidence.
3. Complete the requested material work.
4. Update the canonical local records and run their checker when the project uses the canonical layout.
5. Generate the state card from the updated records.
6. Run the pre-publish checklist below.
7. Output the card as a standalone final artifact suitable for saving as a Project Source.
8. Tell the user which manual Project Source actions remain.

If repository records are unavailable, label that limitation in `Source checkpoint` and do not invent a canonical update.

## CURRENT PROJECT STATE template

```markdown
# CURRENT PROJECT STATE — YYYY-MM-DD HH:MM TZ

| Field | Value |
|---|---|
| Project | <project name> |
| Updated | <ISO 8601 timestamp with timezone> |
| Producer | <ChatGPT Work or Codex> |
| Source checkpoint | <commit, project-relative path, receipt, or unavailable> |
| Current milestone | <stable milestone ID and title> |
| Current checkpoint | <last complete atomic boundary> |
| Verified route | <stable route ID or none> |

## Current outcome

<One sentence describing the confirmed current state.>

## Completed and locked

| Item | Status | Evidence |
|---|---|---|
| <completed work> | completed_locked | <project-relative path, commit, receipt, or stable source name> |

## Active work

| Item | State | Last complete boundary |
|---|---|---|
| <active work> | in_progress | <checkpoint> |

## Next atomic action

<One smallest safe action.>

## Decisions needed

| Decision | Owner | Needed before |
|---|---|---|
| none | — | — |

## Blockers and risks

| Item | State | Impact |
|---|---|---|
| none | — | — |

## Evidence checked

| Evidence | Supports |
|---|---|
| <project-relative path, commit, receipt, or stable source name> | <claim> |

## Do not repeat

- <work already covered by trustworthy evidence>

## Consumer boundary

- This is a read-only snapshot for project chats.
- Ordinary Chat has not run local scripts or changed repository files.
```

Use `none` rather than omitting an empty field. Keep the card compact; summarize evidence rather than copying logs or sensitive content.

## Save and replace the live source

1. In the project chat, save the response containing the new card to the project.
2. Confirm the new source appears in the project's Sources area.
3. Remove the previous live `CURRENT PROJECT STATE` source.
4. If immediate removal is not possible, keep both temporarily and let the timestamp rule select the newest one.
5. Leave detailed history in the original Work/Codex chat and canonical history record.

Never say the source was saved, replaced, or deleted unless the relevant action was actually confirmed.

## Pre-publish checklist

- The timestamp includes a timezone and is later than the superseded source.
- The card matches the canonical current checkpoint and current milestone.
- Every `completed_locked` item points to trustworthy evidence.
- The referenced route exists and is verified, or the value is `none`.
- The next action is not already completed and locked.
- Decisions and blockers match the latest local records.
- Evidence uses project-relative paths or stable identifiers, not absolute local paths.
- No secret, credential, token, private key, sensitive payload, or unnecessary raw log is present.
- The card is compact enough to be the first source a consumer reads.
- The response tells the user which save or replacement action remains.
