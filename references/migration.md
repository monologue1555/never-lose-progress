# Compatibility and migration

Read this reference when canonical files are absent, incomplete, customized, or conflict with another declared project authority.

## P0 compatibility boundary

The unified engine operates only on the canonical Markdown system:

```text
.project-continuity/CURRENT.md
.project-continuity/ROADMAP.md
.project-continuity/HISTORY.md
.project-continuity/ROUTES.md
```

It intentionally preserves the v1 storage format while moving parsing, serialization, validation, locking, and report rendering out of the model.

The old initializer and checker script names remain wrappers, so existing commands continue to work.

## Existing custom authority files

If `AGENTS.md`, a project index, or repository documentation declares other status, roadmap, history, or route files:

1. Treat those files as authoritative.
2. Do not run canonical initialization.
3. Do not create `.project-continuity/` as a parallel system.
4. Follow the project's existing update and validation rules.
5. Ask before changing the authority format or location.

The initializer also refuses to create canonical records when likely root-level Markdown authority files already exist.

## Incomplete canonical directory

If `.project-continuity/` exists but any required file is missing, unsafe, oversized, or invalid UTF-8, do not fill gaps automatically. Report the exact validation failure and preserve the directory for inspection.

## Deprecated prescriptive fields

Do not follow legacy next-action fields. On the next material canonical checkpoint, preserve factual content elsewhere and remove deprecated next-action sections. The checker rejects remaining canonical occurrences.

## Future v2 migration

Do not automatically convert Markdown to JSON or JSONL. A future v2 migration must be explicit and must provide:

- a dry-run inventory and semantic diff;
- a legacy reader for current canonical projects;
- one declared authority after cutover;
- schema versioning and rollback instructions;
- event-log crash recovery and materialized-state rebuilding;
- validation that completion locks, evidence, milestones, routes, failures, costs, and non-prescriptive rules survive unchanged.

Until that migration exists and the user authorizes it, `format: markdown-v1` remains canonical.
