#!/usr/bin/env python3
"""Check the canonical NLP continuity files for common consistency failures."""

from __future__ import annotations

import argparse
import json
import re
import stat
import sys
from datetime import date
from pathlib import Path


MAX_FILE_BYTES = 1024 * 1024
REQUIRED = ("CURRENT.md", "ROADMAP.md", "HISTORY.md", "ROUTES.md")
STATUS_VALUES = {
    "completed_locked",
    "completed_unbound",
    "in_progress",
    "blocked",
    "invalid_run",
    "not_started",
    "deferred",
}
ROUTE_STATUS_VALUES = {"candidate", "verified", "deprecated"}
SECRET_PATTERNS = {
    "private_key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "openai_style_key": re.compile(r"\bsk-[A-Za-z0-9_.-]{16,}\b"),
    "aws_access_key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "generic_token_assignment": re.compile(
        r"(?i)\b(api[_ -]?key|access[_ -]?token|secret)\s*[:=]\s*[\"']?[A-Za-z0-9_./+-]{20,}"
    ),
}
DEPRECATED_PRESCRIPTIVE_PATTERNS = {
    "CURRENT.md": {
        "next-action section": re.compile(
            r"^##\s+(?:Next action|Next atomic action|Resume candidate|"
            r"下一(?:步)?(?:最小安全|原子)?动作|最小下一步(?:安全)?动作)\s*$",
            re.IGNORECASE | re.MULTILINE,
        ),
    },
    "HISTORY.md": {
        "next-action entry": re.compile(
            r"^-\s*(?:Next|下一步)\s*[:：]", re.IGNORECASE | re.MULTILINE
        ),
    },
}


def emit(payload: dict[str, object]) -> None:
    print(json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2))


def read_regular(path: Path) -> str:
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode) or info.st_nlink != 1:
        raise ValueError(f"unsafe continuity file: {path.name}")
    if info.st_size > MAX_FILE_BYTES:
        raise ValueError(f"continuity file exceeds {MAX_FILE_BYTES} bytes: {path.name}")
    return path.read_text(encoding="utf-8")


def first_match(pattern: str, text: str) -> str | None:
    match = re.search(pattern, text, re.MULTILINE)
    return match.group(1).strip() if match else None


def section_present(text: str, heading: str) -> bool:
    return re.search(rf"^##\s+{re.escape(heading)}\s*$", text, re.MULTILINE) is not None


def check(root: Path) -> dict[str, object]:
    continuity = root / ".project-continuity"
    failures: list[str] = []
    warnings: list[str] = []
    texts: dict[str, str] = {}

    if not continuity.is_dir() or continuity.is_symlink():
        return {
            "status": "fail",
            "failures": ["canonical continuity directory is missing or unsafe"],
            "warnings": [],
        }

    for name in REQUIRED:
        path = continuity / name
        try:
            texts[name] = read_regular(path)
        except (OSError, UnicodeError, ValueError) as exc:
            failures.append(str(exc))

    if failures:
        return {"status": "fail", "failures": sorted(set(failures)), "warnings": []}

    current = texts["CURRENT.md"]
    roadmap = texts["ROADMAP.md"]
    history = texts["HISTORY.md"]
    routes = texts["ROUTES.md"]

    for heading in (
        "Outcome",
        "Completion locks",
        "Current facts",
        "Active blocker",
        "Decision needed",
        "Evidence",
    ):
        if not section_present(current, heading):
            failures.append(f"CURRENT.md missing section: {heading}")

    for heading in ("North star", "Critical path", "Decision gates"):
        if not section_present(roadmap, heading):
            failures.append(f"ROADMAP.md missing section: {heading}")

    updated = first_match(r"^Updated:\s*(\d{4}-\d{2}-\d{2})\s*$", current)
    milestone = first_match(r"^Current milestone:\s*(\S+)\s*$", current)
    checkpoint = first_match(r"^Current checkpoint:\s*(.+?)\s*$", current)
    route = first_match(r"^Verified route:\s*(\S+)\s*$", current)

    if updated is None:
        failures.append("CURRENT.md has no valid Updated date")
    else:
        try:
            updated_date = date.fromisoformat(updated)
            if updated_date > date.today():
                failures.append("CURRENT.md Updated date is in the future")
        except ValueError:
            failures.append("CURRENT.md Updated date is invalid")
            updated_date = None

    if not checkpoint:
        failures.append("CURRENT.md has no checkpoint")

    roadmap_milestones = set(
        re.findall(r"^##\s+(M[0-9A-Za-z_.-]+)\s+[—-]\s+.+$", roadmap, re.MULTILINE)
    )
    if not milestone:
        failures.append("CURRENT.md has no current milestone")
    elif milestone not in roadmap_milestones:
        failures.append(f"current milestone does not exist in ROADMAP.md: {milestone}")

    milestone_statuses = re.findall(
        r"^Status:\s*([a-z_]+)\s*$", roadmap, re.MULTILINE
    )
    for value in milestone_statuses:
        if value not in STATUS_VALUES:
            failures.append(f"ROADMAP.md has unknown milestone status: {value}")
    if not milestone_statuses:
        failures.append("ROADMAP.md has no milestone statuses")

    route_entries: dict[str, str] = {}
    route_headers = list(
        re.finditer(r"^##\s+(R[0-9A-Za-z_.-]+)\s+[—-]\s+.+$", routes, re.MULTILINE)
    )
    for index, header in enumerate(route_headers):
        end = route_headers[index + 1].start() if index + 1 < len(route_headers) else len(routes)
        body = routes[header.end() : end]
        status_value = first_match(r"^Status:\s*([a-z_]+)\s*$", body)
        if status_value is None:
            failures.append(f"route has no status: {header.group(1)}")
        elif status_value not in ROUTE_STATUS_VALUES:
            failures.append(f"route has unknown status: {header.group(1)}={status_value}")
        else:
            route_entries[header.group(1)] = status_value

    if route and route.lower() != "none":
        if route not in route_entries:
            failures.append(f"verified route does not exist in ROUTES.md: {route}")
        elif route_entries[route] != "verified":
            failures.append(f"CURRENT.md references a non-verified route: {route}")

    history_dates = re.findall(
        r"^##\s+(\d{4}-\d{2}-\d{2})\s+[—-]\s+.+$", history, re.MULTILINE
    )
    if not history_dates:
        failures.append("HISTORY.md has no dated entry")
    elif updated:
        try:
            newest_history = max(date.fromisoformat(value) for value in history_dates)
            if newest_history < date.fromisoformat(updated):
                failures.append("newest HISTORY.md entry is older than CURRENT.md")
        except ValueError:
            failures.append("HISTORY.md contains an invalid date")

    for name, text in texts.items():
        for label, pattern in DEPRECATED_PRESCRIPTIVE_PATTERNS.get(name, {}).items():
            if pattern.search(text):
                failures.append(f"{name} contains deprecated prescriptive field: {label}")
        for label, pattern in SECRET_PATTERNS.items():
            if pattern.search(text):
                failures.append(f"{name} contains a possible secret: {label}")

    if "pending" in current.lower() and milestone in {"M0", None}:
        warnings.append("baseline still contains pending information")

    return {
        "status": "pass" if not failures else "fail",
        "current_milestone": milestone,
        "current_checkpoint": checkpoint,
        "verified_route": route,
        "milestone_count": len(roadmap_milestones),
        "route_count": len(route_entries),
        "history_entry_count": len(history_dates),
        "failures": sorted(set(failures)),
        "warnings": sorted(set(warnings)),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate a canonical NLP project continuity system"
    )
    parser.add_argument("--root", default=".", help="project root")
    args = parser.parse_args()

    root = Path(args.root).expanduser().resolve()
    if not root.is_dir() or root.is_symlink():
        emit({"status": "fail", "failures": ["project root is missing or unsafe"]})
        return 2

    result = check(root)
    emit(result)
    return 0 if result["status"] == "pass" else 2


if __name__ == "__main__":
    sys.exit(main())
