#!/usr/bin/env python3
"""Create a minimal continuity system without overwriting existing project memory."""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path


TARGET_DIR = ".project-continuity"
TARGET_FILES = ("CURRENT.md", "ROADMAP.md", "HISTORY.md", "ROUTES.md")
LIKELY_AUTHORITY = re.compile(
    r"(current|status|progress|history|roadmap|milestone|continuity)",
    re.IGNORECASE,
)


def emit(payload: dict[str, object]) -> None:
    print(json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2))


def regular_root(value: str) -> Path:
    root = Path(value).expanduser().resolve()
    if not root.is_dir() or root.is_symlink():
        raise ValueError("project root must be a real directory")
    return root


def existing_authority_candidates(root: Path) -> list[str]:
    candidates: set[str] = set()
    for child in root.iterdir():
        if (
            child.is_file()
            and not child.is_symlink()
            and child.suffix.lower() == ".md"
            and LIKELY_AUTHORITY.search(child.name)
        ):
            candidates.add(child.relative_to(root).as_posix())
    return sorted(candidates)


def templates(today: str) -> dict[str, str]:
    return {
        "CURRENT.md": f"""# Project Current State

Updated: {today}
Current milestone: M0
Current checkpoint: continuity system initialized
Verified route: none

## Outcome

The project continuity system exists; the project baseline still needs confirmation.

## Completion locks

| Item | Status | Evidence |
|---|---|---|
| Continuity system | completed_locked | `.project-continuity/` |

## Current facts

- No project-specific completion claim has been recorded yet.

## Active blocker

- none

## Next action

Confirm the north star, critical path, current checkpoint, and first deliverable.

## Decision needed

- none

## Evidence

- `.project-continuity/`
""",
        "ROADMAP.md": """# Project Roadmap

## North star

Define the final project outcome and its claim boundary.

## Critical path

M0 → M1

## M0 — Establish project baseline

Status: in_progress
Dependencies: none
Definition of done:
- The north star is explicit.
- The current checkpoint is supported by evidence.
- The first deliverable has an observable definition of done.
Evidence:
- pending

## M1 — Deliver the first verified outcome

Status: not_started
Dependencies: M0
Definition of done:
- Define an observable completion condition.
Evidence:
- pending

## Decision gates

| Gate | Needed before | Owner | Status |
|---|---|---|---|
| D1 | M1 | project owner | pending |
""",
        "HISTORY.md": f"""# Project History

> Append-only. Add new entries directly below this note, newest first.

## {today} — Continuity system initialized

- Goal: Establish durable project continuity.
- Result: Created the current state, roadmap, history, and route registry.
- Evidence: `.project-continuity/`
- Failure or decision: none
- Actual cost: not recorded
- Checkpoint: continuity system initialized
- Next: Confirm the project baseline and first deliverable.
""",
        "ROUTES.md": """# Verified Success Routes

> Record only routes proven by real execution. Plans and dry runs remain candidates.

No route has been verified yet.
""",
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Create a minimal NLP project continuity system"
    )
    parser.add_argument("--root", default=".", help="project root")
    args = parser.parse_args()

    try:
        root = regular_root(args.root)
    except ValueError as exc:
        emit({"status": "fail", "error": str(exc)})
        return 2

    target = root / TARGET_DIR
    if target.exists() or target.is_symlink():
        if (
            target.is_dir()
            and not target.is_symlink()
            and all((target / name).is_file() for name in TARGET_FILES)
        ):
            emit(
                {
                    "status": "already_initialized",
                    "root": str(root),
                    "continuity_root": str(target),
                }
            )
            return 0
        emit(
            {
                "status": "fail",
                "error": "an incomplete or unsafe continuity directory already exists",
                "path": str(target),
            }
        )
        return 2

    candidates = existing_authority_candidates(root)
    if candidates:
        emit(
            {
                "status": "existing_system_detected",
                "message": "Reuse the existing authority files; no new system was created.",
                "candidates": candidates,
            }
        )
        return 2

    try:
        target.mkdir(mode=0o755)
        created: list[str] = []
        for name, content in templates(date.today().isoformat()).items():
            path = target / name
            with path.open("x", encoding="utf-8", newline="\n") as handle:
                handle.write(content)
            created.append(path.relative_to(root).as_posix())
    except Exception as exc:
        for name in TARGET_FILES:
            path = target / name
            if path.is_file() and not path.is_symlink():
                path.unlink()
        if target.is_dir() and not any(target.iterdir()):
            target.rmdir()
        emit({"status": "fail", "error": f"{type(exc).__name__}: {exc}"})
        return 2

    emit(
        {
            "status": "created",
            "root": str(root),
            "continuity_root": str(target),
            "files": created,
        }
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
