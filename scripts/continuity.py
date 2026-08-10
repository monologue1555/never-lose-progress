#!/usr/bin/env python3
"""Transactional facade for the canonical Markdown continuity records."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import stat
import sys
import tempfile
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Iterator

_V2_SPEC = importlib.util.spec_from_file_location(
    "never_lose_progress_continuity_v2", Path(__file__).with_name("continuity_v2.py")
)
if _V2_SPEC is None or _V2_SPEC.loader is None:
    raise RuntimeError("cannot load continuity_v2 engine")
v2 = importlib.util.module_from_spec(_V2_SPEC)
_V2_SPEC.loader.exec_module(v2)


TARGET_DIR = ".project-continuity"
TARGET_FILES = ("CURRENT.md", "ROADMAP.md", "HISTORY.md", "ROUTES.md")
MAX_FILE_BYTES = 1024 * 1024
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
LIKELY_AUTHORITY = re.compile(
    r"(current|status|progress|history|roadmap|milestone|continuity)",
    re.IGNORECASE,
)
MILESTONE_HEADER = re.compile(
    r"^##\s+(M[0-9A-Za-z_.-]+)\s+[—-]\s+(.+?)\s*$", re.MULTILINE
)
ROUTE_HEADER = re.compile(r"^##\s+(R[0-9A-Za-z_.-]+)\s+[—-]\s+(.+?)\s*$", re.MULTILINE)
HISTORY_HEADER = re.compile(
    r"^##\s+(\d{4}-\d{2}-\d{2})\s+[—-]\s+(.+?)\s*$", re.MULTILINE
)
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
            r"^##\s+(?:Next|Next action|Next atomic action|Resume candidate|"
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
TRANSACTION_FIELDS = {
    "base_revision",
    "transaction_id",
    "history_title",
    "goal",
    "result",
    "checkpoint",
    "outcome",
    "milestone",
    "verified_route",
    "evidence",
    "cost",
    "failure_or_decision",
    "facts_add",
    "facts_remove",
    "blocker",
    "decision",
    "completion_locks",
    "milestone_updates",
    "roadmap",
    "route_updates",
}


class ContinuityError(Exception):
    """A user-correctable continuity error."""


def emit(payload: dict[str, object], pretty: bool = False) -> None:
    options: dict[str, object] = {
        "ensure_ascii": False,
        "sort_keys": True,
    }
    if pretty:
        options["indent"] = 2
    else:
        options["separators"] = (",", ":")
    print(json.dumps(payload, **options))


def regular_root(value: str) -> Path:
    root = Path(value).expanduser().resolve()
    if not root.is_dir() or root.is_symlink():
        raise ContinuityError("project root must be a real directory")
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
""",
        "ROUTES.md": """# Verified Success Routes

> Record only routes proven by real execution. Plans and dry runs remain candidates.

No route has been verified yet.
""",
    }


def read_regular(path: Path) -> str:
    info = path.lstat()
    if (
        not stat.S_ISREG(info.st_mode)
        or stat.S_ISLNK(info.st_mode)
        or info.st_nlink != 1
    ):
        raise ContinuityError(f"unsafe continuity file: {path.name}")
    if info.st_size > MAX_FILE_BYTES:
        raise ContinuityError(
            f"continuity file exceeds {MAX_FILE_BYTES} bytes: {path.name}"
        )
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise ContinuityError(f"cannot read {path.name}: {exc}") from exc


def read_texts(root: Path) -> dict[str, str]:
    continuity = root / TARGET_DIR
    if not continuity.is_dir() or continuity.is_symlink():
        raise ContinuityError("canonical continuity directory is missing or unsafe")
    return {name: read_regular(continuity / name) for name in TARGET_FILES}


def detect_format(root: Path) -> str:
    continuity = root / TARGET_DIR
    if not continuity.is_dir() or continuity.is_symlink():
        raise ContinuityError("canonical continuity directory is missing or unsafe")
    event_path = continuity / v2.EVENTS_FILE
    if event_path.is_file() and not event_path.is_symlink():
        return "eventlog-v2"
    if all(
        (continuity / name).is_file() and not (continuity / name).is_symlink()
        for name in TARGET_FILES
    ):
        return "markdown-v1"
    raise ContinuityError("canonical continuity directory is incomplete or unsafe")


def revision_for(texts: dict[str, str]) -> str:
    digest = hashlib.sha256()
    for name in TARGET_FILES:
        digest.update(name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(texts[name].encode("utf-8"))
        digest.update(b"\0")
    return f"sha256:{digest.hexdigest()}"


def first_match(pattern: str, text: str) -> str | None:
    match = re.search(pattern, text, re.MULTILINE)
    return match.group(1).strip() if match else None


def section_span(text: str, heading: str) -> tuple[int, int, int] | None:
    header = re.search(rf"^##\s+{re.escape(heading)}\s*$", text, re.MULTILINE)
    if not header:
        return None
    next_header = re.search(r"^##\s+", text[header.end() :], re.MULTILINE)
    end = header.end() + next_header.start() if next_header else len(text)
    return header.start(), header.end(), end


def section_body(text: str, heading: str) -> str | None:
    span = section_span(text, heading)
    if span is None:
        return None
    return text[span[1] : span[2]].strip()


def replace_section(text: str, heading: str, body: str) -> str:
    span = section_span(text, heading)
    if span is None:
        raise ContinuityError(f"missing section: {heading}")
    block = f"## {heading}\n\n{body.strip()}\n\n"
    suffix = text[span[2] :].lstrip("\r\n")
    result = text[: span[0]] + block + suffix
    return result.rstrip() + "\n"


def replace_metadata(text: str, label: str, value: str) -> str:
    pattern = re.compile(rf"^{re.escape(label)}:\s*.*$", re.MULTILINE)
    if len(pattern.findall(text)) != 1:
        raise ContinuityError(f"expected exactly one {label} field")
    return pattern.sub(f"{label}: {value}", text, count=1)


def parse_bullets(body: str | None) -> list[str]:
    if not body:
        return []
    values = [
        match.group(1).strip()
        for match in re.finditer(r"^-\s+(.+?)\s*$", body, re.MULTILINE)
    ]
    return [] if len(values) == 1 and values[0].lower() == "none" else values


def render_bullets(values: list[str], empty: str = "none") -> str:
    return "\n".join(f"- {value}" for value in values) if values else f"- {empty}"


def parse_table(body: str | None) -> list[list[str]]:
    if not body:
        return []
    rows: list[list[str]] = []
    for line in body.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [
            cell.strip().replace("\\|", "|")
            for cell in line.strip().strip("|").split("|")
        ]
        if not cells or all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells):
            continue
        rows.append(cells)
    return rows


def escape_cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ").strip()


def parse_completion_locks(current: str) -> list[dict[str, str]]:
    rows = parse_table(section_body(current, "Completion locks"))
    locks: list[dict[str, str]] = []
    for row in rows:
        if len(row) < 3 or row[0].lower() == "item":
            continue
        locks.append({"item": row[0], "status": row[1], "evidence": row[2]})
    return locks


def render_completion_locks(locks: list[dict[str, str]]) -> str:
    lines = ["| Item | Status | Evidence |", "|---|---|---|"]
    for lock in locks:
        lines.append(
            "| "
            + " | ".join(
                escape_cell(lock[key]) for key in ("item", "status", "evidence")
            )
            + " |"
        )
    return "\n".join(lines)


def named_section_spans(
    text: str, header: re.Pattern[str]
) -> list[tuple[re.Match[str], int]]:
    matches = list(header.finditer(text))
    spans: list[tuple[re.Match[str], int]] = []
    for match in matches:
        next_header = re.search(r"^##\s+", text[match.end() :], re.MULTILINE)
        end = match.end() + next_header.start() if next_header else len(text)
        spans.append((match, end))
    return spans


def labeled_bullets(body: str, label: str) -> list[str]:
    match = re.search(rf"^{re.escape(label)}:\s*$", body, re.MULTILINE)
    if not match:
        return []
    following = body[match.end() :]
    end = re.search(r"^[A-Za-z][A-Za-z ]*:\s*(?:.*)?$", following, re.MULTILINE)
    return parse_bullets(following[: end.start()] if end else following)


def parse_milestones(roadmap: str) -> list[dict[str, object]]:
    milestones: list[dict[str, object]] = []
    for header, end in named_section_spans(roadmap, MILESTONE_HEADER):
        body = roadmap[header.end() : end]
        milestones.append(
            {
                "id": header.group(1),
                "title": header.group(2).strip(),
                "status": first_match(r"^Status:\s*([a-z_]+)\s*$", body),
                "dependencies": first_match(r"^Dependencies:\s*(.+?)\s*$", body),
                "definition_of_done": labeled_bullets(body, "Definition of done"),
                "evidence": labeled_bullets(body, "Evidence"),
            }
        )
    return milestones


def parse_decision_gates(roadmap: str) -> list[dict[str, str]]:
    rows = parse_table(section_body(roadmap, "Decision gates"))
    gates: list[dict[str, str]] = []
    for row in rows:
        if len(row) < 4 or row[0].lower() == "gate":
            continue
        gates.append(
            {
                "id": row[0],
                "needed_before": row[1],
                "owner": row[2],
                "status": row[3],
            }
        )
    return gates


def numbered_values(body: str, label: str) -> list[str]:
    match = re.search(rf"^{re.escape(label)}:\s*$", body, re.MULTILINE)
    if not match:
        return []
    following = body[match.end() :]
    end = re.search(r"^[A-Za-z][A-Za-z ]*:\s*(?:.*)?$", following, re.MULTILINE)
    region = following[: end.start()] if end else following
    return [
        item.group(1).strip()
        for item in re.finditer(r"^\d+\.\s+(.+?)\s*$", region, re.MULTILINE)
    ]


def parse_routes(routes: str) -> list[dict[str, object]]:
    parsed: list[dict[str, object]] = []
    matches = list(ROUTE_HEADER.finditer(routes))
    for index, header in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(routes)
        body = routes[header.end() : end]
        parsed.append(
            {
                "id": header.group(1),
                "title": header.group(2).strip(),
                "status": first_match(r"^Status:\s*([a-z_]+)\s*$", body),
                "applies_to": first_match(r"^Applies to:\s*(.+?)\s*$", body),
                "prerequisites": labeled_bullets(body, "Prerequisites"),
                "canonical_sequence": numbered_values(body, "Canonical sequence"),
                "expected_outputs": labeled_bullets(body, "Expected outputs"),
                "verification": labeled_bullets(body, "Verification"),
                "stop_conditions": labeled_bullets(body, "Stop conditions"),
                "invalidation_conditions": labeled_bullets(
                    body, "Invalidation conditions"
                ),
                "last_successful_evidence": labeled_bullets(
                    body, "Last successful evidence"
                ),
            }
        )
    return parsed


def parse_history(history: str) -> list[dict[str, str]]:
    events: list[dict[str, str]] = []
    headers = list(HISTORY_HEADER.finditer(history))
    for index, header in enumerate(headers):
        end = headers[index + 1].start() if index + 1 < len(headers) else len(history)
        body = history[header.end() : end]
        fields: dict[str, str] = {}
        for item in re.finditer(r"^-\s+([^:\n]+):\s*(.*?)\s*$", body, re.MULTILINE):
            fields[item.group(1).strip().lower()] = item.group(2).strip()
        events.append(
            {
                "date": header.group(1),
                "title": header.group(2).strip(),
                "goal": fields.get("goal", ""),
                "result": fields.get("result", ""),
                "evidence": fields.get("evidence", ""),
                "failure_or_decision": fields.get("failure or decision", ""),
                "cost": fields.get("actual cost", ""),
                "checkpoint": fields.get("checkpoint", ""),
                "transaction": fields.get("transaction", ""),
            }
        )
    return events


def legacy_state_from_texts(texts: dict[str, str]) -> dict[str, object]:
    current_text = texts["CURRENT.md"]
    roadmap_text = texts["ROADMAP.md"]

    def optional_section_value(heading: str) -> str | None:
        values = parse_bullets(section_body(current_text, heading))
        return values[0] if values else None

    milestones = parse_milestones(roadmap_text)
    for milestone in milestones:
        dependencies = str(milestone.get("dependencies") or "none")
        milestone["dependencies"] = (
            []
            if dependencies.lower() == "none"
            else [item.strip() for item in dependencies.split(",") if item.strip()]
        )

    critical_path_text = section_body(roadmap_text, "Critical path") or ""
    critical_path = [
        item.strip().strip("`")
        for item in re.split(r"\s*(?:→|->)\s*", critical_path_text)
        if item.strip()
    ]
    verified_route = first_match(r"^Verified route:\s*(.+?)\s*$", current_text)
    if verified_route is not None and verified_route.lower() == "none":
        verified_route = None

    state: dict[str, object] = {
        "current": {
            "updated": first_match(r"^Updated:\s*(.+?)\s*$", current_text),
            "milestone": first_match(r"^Current milestone:\s*(.+?)\s*$", current_text),
            "checkpoint": first_match(
                r"^Current checkpoint:\s*(.+?)\s*$", current_text
            ),
            "verified_route": verified_route,
            "outcome": section_body(current_text, "Outcome"),
            "completion_locks": parse_completion_locks(current_text),
            "facts": parse_bullets(section_body(current_text, "Current facts")),
            "blocker": optional_section_value("Active blocker"),
            "decision": optional_section_value("Decision needed"),
            "evidence": parse_bullets(section_body(current_text, "Evidence")),
        },
        "roadmap": {
            "north_star": section_body(roadmap_text, "North star"),
            "critical_path": critical_path,
            "milestones": milestones,
            "decision_gates": parse_decision_gates(roadmap_text),
        },
        "routes": parse_routes(texts["ROUTES.md"]),
    }
    return state


def check_texts(texts: dict[str, str]) -> dict[str, object]:
    failures: list[str] = []
    warnings: list[str] = []
    current = texts["CURRENT.md"]
    roadmap = texts["ROADMAP.md"]
    history = texts["HISTORY.md"]
    routes_text = texts["ROUTES.md"]

    for heading in (
        "Outcome",
        "Completion locks",
        "Current facts",
        "Active blocker",
        "Decision needed",
        "Evidence",
    ):
        if section_span(current, heading) is None:
            failures.append(f"CURRENT.md missing section: {heading}")

    for heading in ("North star", "Critical path", "Decision gates"):
        if section_span(roadmap, heading) is None:
            failures.append(f"ROADMAP.md missing section: {heading}")

    metadata_patterns = {
        "Updated": r"^Updated:\s*(\d{4}-\d{2}-\d{2})\s*$",
        "Current milestone": r"^Current milestone:\s*(\S+)\s*$",
        "Current checkpoint": r"^Current checkpoint:\s*(.+?)\s*$",
        "Verified route": r"^Verified route:\s*(\S+)\s*$",
    }
    metadata: dict[str, str | None] = {}
    for label, pattern in metadata_patterns.items():
        matches = re.findall(pattern, current, re.MULTILINE)
        if len(matches) != 1:
            failures.append(f"CURRENT.md must contain exactly one {label} field")
            metadata[label] = None
        else:
            metadata[label] = matches[0].strip()

    updated = metadata["Updated"]
    updated_date: date | None = None
    if updated:
        try:
            updated_date = date.fromisoformat(updated)
            if updated_date > date.today():
                failures.append("CURRENT.md Updated date is in the future")
        except ValueError:
            failures.append("CURRENT.md Updated date is invalid")

    milestone_id = metadata["Current milestone"]
    checkpoint = metadata["Current checkpoint"]
    route_id = metadata["Verified route"]
    if not checkpoint:
        failures.append("CURRENT.md has no checkpoint")

    milestones = parse_milestones(roadmap)
    milestone_map = {str(item["id"]): item for item in milestones}
    if not milestone_id:
        failures.append("CURRENT.md has no current milestone")
    elif milestone_id not in milestone_map:
        failures.append(
            f"current milestone does not exist in ROADMAP.md: {milestone_id}"
        )

    if len(milestone_map) != len(milestones):
        failures.append("ROADMAP.md contains duplicate milestone IDs")
    for item in milestones:
        item_id = str(item["id"])
        status_value = item["status"]
        if status_value not in STATUS_VALUES:
            failures.append(
                f"ROADMAP.md has invalid milestone status: {item_id}={status_value}"
            )
        if not item["dependencies"]:
            failures.append(f"ROADMAP.md milestone has no dependencies: {item_id}")
        if not item["definition_of_done"]:
            failures.append(
                f"ROADMAP.md milestone has no definition of done: {item_id}"
            )
        if not item["evidence"]:
            failures.append(f"ROADMAP.md milestone has no evidence field: {item_id}")
    if not milestones:
        failures.append("ROADMAP.md has no milestones")

    locks = parse_completion_locks(current)
    if not locks:
        warnings.append("CURRENT.md has no completion locks")
    lock_names: set[str] = set()
    for lock in locks:
        if lock["item"] in lock_names:
            failures.append(
                f"CURRENT.md contains duplicate completion lock: {lock['item']}"
            )
        lock_names.add(lock["item"])
        if lock["status"] not in STATUS_VALUES:
            failures.append(
                f"CURRENT.md has invalid completion status: {lock['item']}={lock['status']}"
            )
        if not lock["evidence"]:
            failures.append(
                f"CURRENT.md completion lock has no evidence: {lock['item']}"
            )

    routes = parse_routes(routes_text)
    route_map = {str(item["id"]): item for item in routes}
    if len(route_map) != len(routes):
        failures.append("ROUTES.md contains duplicate route IDs")
    for item in routes:
        item_id = str(item["id"])
        if item["status"] not in ROUTE_STATUS_VALUES:
            failures.append(f"route has invalid status: {item_id}={item['status']}")
        if item["status"] == "verified":
            for field in (
                "applies_to",
                "canonical_sequence",
                "expected_outputs",
                "verification",
                "stop_conditions",
                "invalidation_conditions",
                "last_successful_evidence",
            ):
                if not item[field]:
                    failures.append(f"verified route is missing {field}: {item_id}")

    if route_id and route_id.lower() != "none":
        if route_id not in route_map:
            failures.append(f"verified route does not exist in ROUTES.md: {route_id}")
        elif route_map[route_id]["status"] != "verified":
            failures.append(f"CURRENT.md references a non-verified route: {route_id}")

    events = parse_history(history)
    if not events:
        failures.append("HISTORY.md has no dated entry")
    else:
        parsed_dates: list[date] = []
        for event in events:
            try:
                parsed_dates.append(date.fromisoformat(event["date"]))
            except ValueError:
                failures.append("HISTORY.md contains an invalid date")
            for field in (
                "goal",
                "result",
                "evidence",
                "failure_or_decision",
                "cost",
                "checkpoint",
            ):
                if not event[field]:
                    failures.append(
                        f"HISTORY.md entry {event['date']} is missing {field}"
                    )
        if parsed_dates != sorted(parsed_dates, reverse=True):
            failures.append("HISTORY.md entries are not newest first")
        if updated_date and parsed_dates and parsed_dates[0] < updated_date:
            failures.append("newest HISTORY.md entry is older than CURRENT.md")
        transaction_ids = [
            event["transaction"] for event in events if event["transaction"]
        ]
        if len(transaction_ids) != len(set(transaction_ids)):
            failures.append("HISTORY.md contains duplicate transaction IDs")

    for name, text in texts.items():
        for label, pattern in DEPRECATED_PRESCRIPTIVE_PATTERNS.get(name, {}).items():
            if pattern.search(text):
                failures.append(
                    f"{name} contains deprecated prescriptive field: {label}"
                )
        for label, pattern in SECRET_PATTERNS.items():
            if pattern.search(text):
                failures.append(f"{name} contains a possible secret: {label}")

    if "pending" in current.lower() and milestone_id in {"M0", None}:
        warnings.append("baseline still contains pending information")

    return {
        "status": "pass" if not failures else "fail",
        "current_milestone": milestone_id,
        "current_checkpoint": checkpoint,
        "verified_route": route_id,
        "milestone_count": len(milestones),
        "route_count": len(routes),
        "history_entry_count": len(events),
        "failures": sorted(set(failures)),
        "warnings": sorted(set(warnings)),
    }


def current_scalar(current: str, heading: str) -> str | None:
    values = parse_bullets(section_body(current, heading))
    return values[0] if values else None


def build_sync_payload(texts: dict[str, str]) -> dict[str, object]:
    health = check_texts(texts)
    failures = [str(item) for item in health["failures"]]
    blocking_failures = [
        failure
        for failure in failures
        if "contains deprecated prescriptive field" not in failure
    ]
    if blocking_failures:
        return {
            "status": "fail",
            "revision": revision_for(texts),
            "failures": blocking_failures,
            "warnings": health["warnings"],
        }

    current = texts["CURRENT.md"]
    milestones = parse_milestones(texts["ROADMAP.md"])
    routes = parse_routes(texts["ROUTES.md"])
    events = parse_history(texts["HISTORY.md"])
    milestone_id = str(health["current_milestone"])
    route_id = str(health["verified_route"])
    milestone = next(item for item in milestones if item["id"] == milestone_id)
    route = next((item for item in routes if item["id"] == route_id), None)

    return {
        "status": "ok",
        "format": "markdown-v1",
        "revision": revision_for(texts),
        "updated": first_match(r"^Updated:\s*(\d{4}-\d{2}-\d{2})\s*$", current),
        "milestone": milestone,
        "checkpoint": health["current_checkpoint"],
        "verified_route": route,
        "completion_locks": parse_completion_locks(current),
        "blocker": current_scalar(current, "Active blocker"),
        "decision": current_scalar(current, "Decision needed"),
        "latest_event": events[0],
        "evidence": parse_bullets(section_body(current, "Evidence")),
        "record_health": {
            "milestones": health["milestone_count"],
            "routes": health["route_count"],
            "history_entries": health["history_entry_count"],
        },
        "warnings": [
            *health["warnings"],
            *(f"cleanup required: {failure}" for failure in failures),
        ],
    }


def require_line(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ContinuityError(f"transaction field must be a non-empty string: {field}")
    cleaned = value.strip()
    if "\n" in cleaned or "\r" in cleaned:
        raise ContinuityError(f"transaction field must be one line: {field}")
    return cleaned


def optional_line(value: object, field: str) -> str | None:
    if value is None:
        return None
    return require_line(value, field)


def string_list(value: object, field: str) -> list[str]:
    if not isinstance(value, list):
        raise ContinuityError(f"transaction field must be a list: {field}")
    return [require_line(item, f"{field}[]") for item in value]


def normalize_route_update(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ContinuityError("route_updates[] must be an object")
    required = {
        "id",
        "title",
        "status",
        "applies_to",
        "prerequisites",
        "canonical_sequence",
        "expected_outputs",
        "verification",
        "stop_conditions",
        "invalidation_conditions",
        "last_successful_evidence",
    }
    unknown = set(value) - required
    missing = required - set(value)
    if unknown or missing:
        raise ContinuityError(
            f"route update fields mismatch; missing={sorted(missing)}, unknown={sorted(unknown)}"
        )
    route_id = require_line(value["id"], "route_updates[].id")
    if not re.fullmatch(r"R[0-9A-Za-z_.-]+", route_id):
        raise ContinuityError(f"invalid route ID: {route_id}")
    status_value = require_line(value["status"], "route_updates[].status")
    if status_value not in ROUTE_STATUS_VALUES:
        raise ContinuityError(f"invalid route status: {status_value}")
    normalized: dict[str, object] = {
        "id": route_id,
        "title": require_line(value["title"], "route_updates[].title"),
        "status": status_value,
        "applies_to": require_line(value["applies_to"], "route_updates[].applies_to"),
    }
    for field in required - {"id", "title", "status", "applies_to"}:
        normalized[field] = string_list(value[field], f"route_updates[].{field}")
    if status_value == "verified":
        for field in (
            "canonical_sequence",
            "expected_outputs",
            "verification",
            "stop_conditions",
            "invalidation_conditions",
            "last_successful_evidence",
        ):
            if not normalized[field]:
                raise ContinuityError(f"verified route requires {field}: {route_id}")
    return normalized


def normalize_roadmap_patch(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ContinuityError("roadmap must be an object")
    allowed = {
        "north_star",
        "critical_path",
        "milestone_upserts",
        "milestone_remove",
        "decision_gate_upserts",
        "decision_gate_remove",
    }
    unknown = set(value) - allowed
    if unknown:
        raise ContinuityError(f"unknown roadmap fields: {sorted(unknown)}")

    normalized: dict[str, object] = {}
    if "north_star" in value:
        normalized["north_star"] = require_line(
            value["north_star"], "roadmap.north_star"
        )
    if "critical_path" in value:
        path = string_list(value["critical_path"], "roadmap.critical_path")
        for milestone_id in path:
            if not re.fullmatch(r"M[0-9A-Za-z_.-]+", milestone_id):
                raise ContinuityError(f"invalid milestone ID: {milestone_id}")
        normalized["critical_path"] = path

    milestone_upserts = value.get("milestone_upserts", [])
    if not isinstance(milestone_upserts, list):
        raise ContinuityError("roadmap.milestone_upserts must be a list")
    normalized_milestones: list[dict[str, object]] = []
    milestone_fields = {
        "id",
        "title",
        "status",
        "dependencies",
        "definition_of_done",
        "evidence",
    }
    for item in milestone_upserts:
        if not isinstance(item, dict):
            raise ContinuityError("roadmap.milestone_upserts[] must be an object")
        item_unknown = set(item) - milestone_fields
        if item_unknown or "id" not in item:
            raise ContinuityError(
                "invalid roadmap milestone fields: "
                f"missing={[] if 'id' in item else ['id']}, unknown={sorted(item_unknown)}"
            )
        milestone_id = require_line(item["id"], "roadmap.milestone_upserts[].id")
        if not re.fullmatch(r"M[0-9A-Za-z_.-]+", milestone_id):
            raise ContinuityError(f"invalid milestone ID: {milestone_id}")
        update: dict[str, object] = {"id": milestone_id}
        if "title" in item:
            update["title"] = require_line(
                item["title"], "roadmap.milestone_upserts[].title"
            )
        if "status" in item:
            status_value = require_line(
                item["status"], "roadmap.milestone_upserts[].status"
            )
            if status_value not in STATUS_VALUES:
                raise ContinuityError(f"invalid milestone status: {status_value}")
            update["status"] = status_value
        for field in ("dependencies", "definition_of_done", "evidence"):
            if field in item:
                values = string_list(
                    item[field], f"roadmap.milestone_upserts[].{field}"
                )
                if field == "dependencies":
                    for dependency in values:
                        if not re.fullmatch(r"M[0-9A-Za-z_.-]+", dependency):
                            raise ContinuityError(
                                f"invalid milestone dependency: {dependency}"
                            )
                update[field] = values
        normalized_milestones.append(update)
    milestone_upsert_ids = [str(item["id"]) for item in normalized_milestones]
    if len(milestone_upsert_ids) != len(set(milestone_upsert_ids)):
        raise ContinuityError("roadmap.milestone_upserts contains duplicate IDs")
    normalized["milestone_upserts"] = normalized_milestones

    milestone_remove = string_list(
        value.get("milestone_remove", []), "roadmap.milestone_remove"
    )
    for milestone_id in milestone_remove:
        if not re.fullmatch(r"M[0-9A-Za-z_.-]+", milestone_id):
            raise ContinuityError(f"invalid milestone ID: {milestone_id}")
    if len(milestone_remove) != len(set(milestone_remove)):
        raise ContinuityError("roadmap.milestone_remove contains duplicate IDs")
    overlap = set(milestone_upsert_ids) & set(milestone_remove)
    if overlap:
        raise ContinuityError(
            f"roadmap cannot upsert and remove the same milestone: {sorted(overlap)}"
        )
    normalized["milestone_remove"] = milestone_remove

    gate_upserts = value.get("decision_gate_upserts", [])
    if not isinstance(gate_upserts, list):
        raise ContinuityError("roadmap.decision_gate_upserts must be a list")
    normalized_gates: list[dict[str, str]] = []
    gate_fields = {"id", "needed_before", "owner", "status"}
    for item in gate_upserts:
        if not isinstance(item, dict):
            raise ContinuityError("roadmap.decision_gate_upserts[] must be an object")
        item_unknown = set(item) - gate_fields
        if item_unknown or "id" not in item:
            raise ContinuityError(
                "invalid roadmap decision gate fields: "
                f"missing={[] if 'id' in item else ['id']}, unknown={sorted(item_unknown)}"
            )
        gate = {
            field: require_line(item[field], f"roadmap.decision_gate_upserts[].{field}")
            for field in gate_fields
            if field in item
        }
        normalized_gates.append(gate)
    gate_upsert_ids = [item["id"] for item in normalized_gates]
    if len(gate_upsert_ids) != len(set(gate_upsert_ids)):
        raise ContinuityError("roadmap.decision_gate_upserts contains duplicate IDs")
    normalized["decision_gate_upserts"] = normalized_gates
    gate_remove = string_list(
        value.get("decision_gate_remove", []), "roadmap.decision_gate_remove"
    )
    if len(gate_remove) != len(set(gate_remove)):
        raise ContinuityError("roadmap.decision_gate_remove contains duplicate IDs")
    gate_overlap = set(gate_upsert_ids) & set(gate_remove)
    if gate_overlap:
        raise ContinuityError(
            "roadmap cannot upsert and remove the same decision gate: "
            f"{sorted(gate_overlap)}"
        )
    normalized["decision_gate_remove"] = gate_remove
    return normalized


def normalize_transaction(raw: object) -> dict[str, object]:
    if not isinstance(raw, dict):
        raise ContinuityError("checkpoint input must be one JSON object")
    unknown = set(raw) - TRANSACTION_FIELDS
    if unknown:
        raise ContinuityError(f"unknown transaction fields: {sorted(unknown)}")
    serialized = json.dumps(raw, ensure_ascii=False, sort_keys=True)
    for label, pattern in SECRET_PATTERNS.items():
        if pattern.search(serialized):
            raise ContinuityError(f"transaction contains a possible secret: {label}")

    transaction: dict[str, object] = {
        "base_revision": require_line(raw.get("base_revision"), "base_revision"),
        "goal": require_line(raw.get("goal"), "goal"),
        "result": require_line(raw.get("result"), "result"),
        "checkpoint": require_line(raw.get("checkpoint"), "checkpoint"),
    }
    for field in ("history_title", "outcome", "milestone", "verified_route"):
        if field in raw:
            transaction[field] = require_line(raw[field], field)
    for field in ("failure_or_decision", "blocker", "decision"):
        if field in raw:
            transaction[field] = optional_line(raw[field], field)
    for field in ("evidence", "facts_add", "facts_remove"):
        if field in raw:
            transaction[field] = string_list(raw[field], field)

    cost = raw.get("cost", "not measured")
    if isinstance(cost, dict):
        transaction["cost"] = json.dumps(
            cost, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
    else:
        transaction["cost"] = require_line(cost, "cost")

    locks: list[dict[str, str]] = []
    if "completion_locks" in raw:
        if not isinstance(raw["completion_locks"], list):
            raise ContinuityError("completion_locks must be a list")
        for item in raw["completion_locks"]:
            if not isinstance(item, dict) or set(item) != {
                "item",
                "status",
                "evidence",
            }:
                raise ContinuityError(
                    "completion_locks[] requires item, status, and evidence"
                )
            status_value = require_line(item["status"], "completion_locks[].status")
            if status_value not in STATUS_VALUES:
                raise ContinuityError(f"invalid completion status: {status_value}")
            locks.append(
                {
                    "item": require_line(item["item"], "completion_locks[].item"),
                    "status": status_value,
                    "evidence": require_line(
                        item["evidence"], "completion_locks[].evidence"
                    ),
                }
            )
    transaction["completion_locks"] = locks

    milestone_updates: list[dict[str, object]] = []
    if "milestone_updates" in raw:
        if not isinstance(raw["milestone_updates"], list):
            raise ContinuityError("milestone_updates must be a list")
        for item in raw["milestone_updates"]:
            if not isinstance(item, dict):
                raise ContinuityError("milestone_updates[] must be an object")
            unknown_fields = set(item) - {"id", "status", "evidence"}
            if unknown_fields or "id" not in item or "status" not in item:
                raise ContinuityError(
                    f"invalid milestone update fields: {sorted(unknown_fields)}"
                )
            item_id = require_line(item["id"], "milestone_updates[].id")
            if not re.fullmatch(r"M[0-9A-Za-z_.-]+", item_id):
                raise ContinuityError(f"invalid milestone ID: {item_id}")
            status_value = require_line(item["status"], "milestone_updates[].status")
            if status_value not in STATUS_VALUES:
                raise ContinuityError(f"invalid milestone status: {status_value}")
            update: dict[str, object] = {"id": item_id, "status": status_value}
            if "evidence" in item:
                update["evidence"] = string_list(
                    item["evidence"], "milestone_updates[].evidence"
                )
            milestone_updates.append(update)
    transaction["milestone_updates"] = milestone_updates

    if "roadmap" in raw:
        roadmap_patch = normalize_roadmap_patch(raw["roadmap"])
        simple_ids = {str(item["id"]) for item in milestone_updates}
        structural_ids = {
            str(item["id"])
            for item in roadmap_patch["milestone_upserts"]
            if isinstance(item, dict)
        } | set(roadmap_patch["milestone_remove"])
        overlap = simple_ids & structural_ids
        if overlap:
            raise ContinuityError(
                "milestone_updates and roadmap structural operations overlap: "
                f"{sorted(overlap)}"
            )
        transaction["roadmap"] = roadmap_patch

    if "route_updates" in raw:
        if not isinstance(raw["route_updates"], list):
            raise ContinuityError("route_updates must be a list")
        transaction["route_updates"] = [
            normalize_route_update(item) for item in raw["route_updates"]
        ]
    else:
        transaction["route_updates"] = []

    if "transaction_id" in raw:
        transaction_id = require_line(raw["transaction_id"], "transaction_id")
        if not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", transaction_id):
            raise ContinuityError("transaction_id contains unsupported characters")
    else:
        semantic = {key: value for key, value in raw.items() if key != "base_revision"}
        digest = hashlib.sha256(
            json.dumps(
                semantic,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        transaction_id = f"sha256:{digest}"
    transaction["transaction_id"] = transaction_id
    transaction["provided"] = set(raw)
    return transaction


def remove_deprecated_sections(current: str) -> str:
    headings = (
        "Next action",
        "Next",
        "Next atomic action",
        "Resume candidate",
        "下一步",
        "下一最小安全动作",
        "下一原子动作",
        "最小下一步动作",
        "最小下一步安全动作",
    )
    for heading in headings:
        span = section_span(current, heading)
        if span:
            current = (
                current[: span[0]] + current[span[2] :].lstrip("\r\n")
            ).rstrip() + "\n"
    return current


def apply_current(current: str, tx: dict[str, object]) -> str:
    provided = tx["provided"]
    assert isinstance(provided, set)
    current = replace_metadata(current, "Updated", date.today().isoformat())
    current = replace_metadata(current, "Current checkpoint", str(tx["checkpoint"]))
    if "milestone" in provided:
        current = replace_metadata(current, "Current milestone", str(tx["milestone"]))
    if "verified_route" in provided:
        current = replace_metadata(current, "Verified route", str(tx["verified_route"]))
    current = replace_section(current, "Outcome", str(tx.get("outcome", tx["result"])))

    lock_updates = tx["completion_locks"]
    assert isinstance(lock_updates, list)
    if lock_updates:
        locks = parse_completion_locks(current)
        positions = {item["item"]: index for index, item in enumerate(locks)}
        for update in lock_updates:
            assert isinstance(update, dict)
            if update["item"] in positions:
                locks[positions[str(update["item"])]] = update
            else:
                positions[str(update["item"])] = len(locks)
                locks.append(update)
        current = replace_section(
            current, "Completion locks", render_completion_locks(locks)
        )

    if "facts_add" in provided or "facts_remove" in provided:
        facts = parse_bullets(section_body(current, "Current facts"))
        removals = set(tx.get("facts_remove", []))
        facts = [fact for fact in facts if fact not in removals]
        for fact in tx.get("facts_add", []):
            if fact not in facts:
                facts.append(str(fact))
        current = replace_section(current, "Current facts", render_bullets(facts))

    if "blocker" in provided:
        blocker = tx.get("blocker")
        current = replace_section(
            current, "Active blocker", render_bullets([str(blocker)] if blocker else [])
        )
    if "decision" in provided:
        decision = tx.get("decision")
        current = replace_section(
            current,
            "Decision needed",
            render_bullets([str(decision)] if decision else []),
        )
    if "evidence" in provided:
        evidence = tx.get("evidence", [])
        assert isinstance(evidence, list)
        current = replace_section(
            current, "Evidence", render_bullets([str(item) for item in evidence])
        )
    return remove_deprecated_sections(current)


def replace_labeled_bullets(block: str, label: str, values: list[str]) -> str:
    match = re.search(rf"^{re.escape(label)}:\s*$", block, re.MULTILINE)
    if not match:
        raise ContinuityError(f"missing {label} field")
    following = block[match.end() :]
    next_label = re.search(r"^[A-Za-z][A-Za-z ]*:\s*(?:.*)?$", following, re.MULTILINE)
    end = match.end() + (next_label.start() if next_label else len(following))
    replacement = f"{label}:\n{render_bullets(values, empty='pending')}\n"
    return (
        block[: match.start()] + replacement + block[end:].lstrip("\r\n")
    ).rstrip() + "\n"


def apply_milestone_updates(roadmap: str, updates: list[dict[str, object]]) -> str:
    for update in updates:
        target = str(update["id"])
        span = next(
            (
                (header, end)
                for header, end in named_section_spans(roadmap, MILESTONE_HEADER)
                if header.group(1) == target
            ),
            None,
        )
        if span is None:
            raise ContinuityError(
                f"milestone update targets an unknown milestone: {target}"
            )
        header, end = span
        block = roadmap[header.start() : end]
        status_pattern = re.compile(r"^Status:\s*[a-z_]+\s*$", re.MULTILINE)
        if len(status_pattern.findall(block)) != 1:
            raise ContinuityError(f"milestone has no unique status field: {target}")
        block = status_pattern.sub(f"Status: {update['status']}", block, count=1)
        if "evidence" in update:
            evidence = update["evidence"]
            assert isinstance(evidence, list)
            block = replace_labeled_bullets(
                block, "Evidence", [str(item) for item in evidence]
            )
        roadmap = (
            roadmap[: header.start()]
            + block.rstrip()
            + "\n\n"
            + roadmap[end:].lstrip("\r\n")
        )
    return roadmap.rstrip() + "\n"


def render_route(route: dict[str, object]) -> str:
    def bullets(field: str) -> str:
        values = route[field]
        assert isinstance(values, list)
        return render_bullets([str(value) for value in values])

    sequence = route["canonical_sequence"]
    assert isinstance(sequence, list)
    sequence_text = "\n".join(
        f"{index}. {value}" for index, value in enumerate(sequence, start=1)
    )
    return f"""## {route["id"]} — {route["title"]}

Status: {route["status"]}
Applies to: {route["applies_to"]}
Prerequisites:
{bullets("prerequisites")}

Canonical sequence:
{sequence_text}

Expected outputs:
{bullets("expected_outputs")}

Verification:
{bullets("verification")}

Stop conditions:
{bullets("stop_conditions")}

Invalidation conditions:
{bullets("invalidation_conditions")}

Last successful evidence:
{bullets("last_successful_evidence")}
"""


def apply_route_updates(routes: str, updates: list[dict[str, object]]) -> str:
    for update in updates:
        target = str(update["id"])
        matches = list(ROUTE_HEADER.finditer(routes))
        existing_index = next(
            (
                index
                for index, header in enumerate(matches)
                if header.group(1) == target
            ),
            None,
        )
        rendered = render_route(update).rstrip() + "\n"
        if existing_index is None:
            routes = re.sub(
                r"^No route has been verified yet\.\s*$", "", routes, flags=re.MULTILINE
            ).rstrip()
            routes += "\n\n" + rendered
        else:
            start = matches[existing_index].start()
            end = (
                matches[existing_index + 1].start()
                if existing_index + 1 < len(matches)
                else len(routes)
            )
            routes = routes[:start] + rendered + "\n" + routes[end:].lstrip("\r\n")
    return routes.rstrip() + "\n"


def insert_history(history: str, tx: dict[str, object]) -> str:
    evidence = tx.get("evidence", [])
    assert isinstance(evidence, list)
    failure_or_decision = tx.get("failure_or_decision") or "none"
    title = str(tx.get("history_title", tx["checkpoint"]))
    entry = f"""## {date.today().isoformat()} — {title}

- Goal: {tx["goal"]}
- Result: {tx["result"]}
- Evidence: {"; ".join(str(item) for item in evidence) if evidence else "none"}
- Failure or decision: {failure_or_decision}
- Actual cost: {tx["cost"]}
- Checkpoint: {tx["checkpoint"]}
- Transaction: {tx["transaction_id"]}
"""
    first = HISTORY_HEADER.search(history)
    if first:
        return (
            history[: first.start()]
            + entry.rstrip()
            + "\n\n"
            + history[first.start() :].lstrip("\r\n")
        )
    return history.rstrip() + "\n\n" + entry


def remove_deprecated_history_entries(history: str) -> str:
    pattern = DEPRECATED_PRESCRIPTIVE_PATTERNS["HISTORY.md"]["next-action entry"]
    cleaned = pattern.sub("", history)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.rstrip() + "\n"


def transaction_already_applied(history: str, transaction_id: str) -> bool:
    return (
        re.search(
            rf"^-\s+Transaction:\s*{re.escape(transaction_id)}\s*$",
            history,
            re.MULTILINE,
        )
        is not None
    )


@contextmanager
def update_lock(root: Path) -> Iterator[None]:
    lock_root = Path(tempfile.gettempdir()) / "never-lose-progress-locks"
    lock_root.mkdir(mode=0o700, exist_ok=True)
    lock_name = (
        hashlib.sha256(str(root).casefold().encode("utf-8")).hexdigest() + ".lock"
    )
    handle = (lock_root / lock_name).open("a+b")
    try:
        handle.seek(0, os.SEEK_END)
        if handle.tell() == 0:
            handle.write(b"\0")
            handle.flush()
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ContinuityError(
                "another continuity checkpoint is in progress"
            ) from exc
        yield
    finally:
        try:
            handle.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        handle.close()


def write_texts(root: Path, before: dict[str, str], after: dict[str, str]) -> list[str]:
    continuity = root / TARGET_DIR
    changed = [name for name in TARGET_FILES if before[name] != after[name]]
    temporary: dict[str, Path] = {}
    try:
        for name in changed:
            descriptor, raw_path = tempfile.mkstemp(
                prefix=f".{name}.", suffix=".tmp", dir=continuity
            )
            path = Path(raw_path)
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(after[name])
                handle.flush()
                os.fsync(handle.fileno())
            temporary[name] = path
        for name in changed:
            os.replace(temporary[name], continuity / name)
            temporary.pop(name, None)
    finally:
        for path in temporary.values():
            try:
                path.unlink()
            except OSError:
                pass
    return changed


def checkpoint_v1(root: Path, raw: object) -> dict[str, object]:
    tx = normalize_transaction(raw)
    with update_lock(root):
        before = read_texts(root)
        baseline = check_texts(before)
        baseline_failures = [str(item) for item in baseline["failures"]]
        blocking_failures = [
            failure
            for failure in baseline_failures
            if "contains deprecated prescriptive field" not in failure
        ]
        if blocking_failures:
            raise ContinuityError(
                "canonical records failed validation before checkpoint: "
                + "; ".join(blocking_failures)
            )
        transaction_id = str(tx["transaction_id"])
        if transaction_already_applied(before["HISTORY.md"], transaction_id):
            return {
                "status": "already_applied",
                "transaction_id": transaction_id,
                "revision": revision_for(before),
                "changed": [],
            }
        actual_revision = revision_for(before)
        if tx["base_revision"] != actual_revision:
            raise ContinuityError(
                f"revision conflict: expected {tx['base_revision']}, actual {actual_revision}"
            )

        after = dict(before)
        after["CURRENT.md"] = apply_current(before["CURRENT.md"], tx)
        updates = tx["milestone_updates"]
        assert isinstance(updates, list)
        after["ROADMAP.md"] = apply_milestone_updates(before["ROADMAP.md"], updates)
        route_updates = tx["route_updates"]
        assert isinstance(route_updates, list)
        after["ROUTES.md"] = apply_route_updates(before["ROUTES.md"], route_updates)
        after["HISTORY.md"] = insert_history(
            remove_deprecated_history_entries(before["HISTORY.md"]), tx
        )

        candidate = check_texts(after)
        if candidate["status"] != "pass":
            raise ContinuityError(
                "checkpoint would create invalid records: "
                + "; ".join(str(item) for item in candidate["failures"])
            )
        changed = write_texts(root, before, after)
        return {
            "status": "applied",
            "transaction_id": transaction_id,
            "revision": revision_for(after),
            "changed": changed,
            "warnings": candidate["warnings"],
        }


def checkpoint(root: Path, raw: object) -> dict[str, object]:
    transaction = normalize_transaction(raw)
    with update_lock(root):
        format_name = detect_format(root)
        if format_name == "markdown-v1":
            raise ContinuityError(
                "markdown-v1 is read-only; run migrate --apply before checkpoint"
            )
        return v2.checkpoint(root, transaction)


STATUS_DISPLAY = {
    "completed_locked": "✅ Completed",
    "completed_unbound": "✅ Completed (unbound)",
    "in_progress": "🟡 In progress",
    "blocked": "🔴 Blocked",
    "invalid_run": "🔴 Invalid run",
    "not_started": "⬜ Not started",
    "deferred": "⏸ Deferred",
}


def render_report(root: Path, texts: dict[str, str]) -> str:
    sync = build_sync_payload(texts)
    if sync["status"] != "ok":
        raise ContinuityError("cannot render a report from invalid continuity records")
    milestones = parse_milestones(texts["ROADMAP.md"])
    gates = parse_decision_gates(texts["ROADMAP.md"])
    milestone = sync["milestone"]
    assert isinstance(milestone, dict)
    milestone_id = str(milestone["id"])
    milestone_status = str(milestone["status"])
    completed = sum(1 for item in milestones if item["status"] == "completed_locked")
    relevant_gates = [
        gate
        for gate in gates
        if gate["needed_before"] == milestone_id
        and gate["status"].lower() != "completed"
    ]
    gate_text = (
        ", ".join(f"{gate['id']} {gate['status']}" for gate in relevant_gates) or "none"
    )
    checkpoint_value = str(sync["checkpoint"])
    lines = [
        f"# {root.name} current progress",
        "",
        f"> {STATUS_DISPLAY.get(milestone_status, milestone_status)} — {milestone_id} at {checkpoint_value}; last confirmed {sync['updated']}.",
        "",
        "| Current stage | Progress | Status | Decision gate |",
        "|---|---:|---|---|",
        f"| {escape_cell(milestone_id)} | {completed}/{len(milestones)} milestones | {STATUS_DISPLAY.get(milestone_status, milestone_status)} | {escape_cell(gate_text)} |",
    ]
    locks = sync["completion_locks"]
    assert isinstance(locks, list)
    if locks:
        lines.extend(
            [
                "",
                "**Completed and locked**",
                "",
                "| Locked work | Status | Evidence |",
                "|---|---|---|",
            ]
        )
        for lock in locks:
            assert isinstance(lock, dict)
            lines.append(
                f"| {escape_cell(str(lock['item']))} | {STATUS_DISPLAY.get(str(lock['status']), str(lock['status']))} | {escape_cell(str(lock['evidence']))} |"
            )

    latest = sync["latest_event"]
    assert isinstance(latest, dict)
    lines.extend(
        [
            "",
            "**Active checkpoint**",
            "",
            "| Item | Confirmed fact |",
            "|---|---|",
            f"| Last verified progress | {escape_cell(str(latest['date']))}: {escape_cell(checkpoint_value)} |",
            f"| Evidence | {escape_cell(str(latest['evidence']) or 'none')} |",
            f"| Blocker | {escape_cell(str(sync['blocker']) if sync['blocker'] else 'none')} |",
            f"| Decision needed | {escape_cell(str(sync['decision']) if sync['decision'] else 'none')} |",
            "",
            "**Roadmap**",
            "",
            "| Milestone | Status | Dependencies | Definition of done |",
            "|---|---|---|---|",
        ]
    )
    for item in milestones:
        done = item["definition_of_done"]
        assert isinstance(done, list)
        lines.append(
            f"| {escape_cell(str(item['id']))} | {STATUS_DISPLAY.get(str(item['status']), str(item['status']))} | {escape_cell(str(item['dependencies']))} | {escape_cell('; '.join(str(value) for value in done))} |"
        )
    health = sync["record_health"]
    assert isinstance(health, dict)
    lines.extend(
        [
            "",
            "**Continuity records**",
            "",
            "| Record | Status |",
            "|---|---|",
            "| Current state | ✅ Valid |",
            f"| Roadmap | ✅ {health['milestones']} milestones |",
            f"| History | ✅ {health['history_entries']} entries |",
            f"| Verified routes | ✅ {health['routes']} recorded |",
            "",
            f"Last verified boundary: {checkpoint_value}.",
        ]
    )
    return "\n".join(lines) + "\n"


def command_init(root: Path) -> tuple[int, dict[str, object]]:
    target = root / TARGET_DIR
    if target.exists() or target.is_symlink():
        try:
            format_name = detect_format(root)
        except ContinuityError:
            format_name = None
        if format_name is not None:
            return 0, {
                "status": "already_initialized",
                "format": format_name,
                "root": str(root),
                "continuity_root": str(target),
            }
        return 2, {
            "status": "fail",
            "error": "an incomplete or unsafe continuity directory already exists",
            "path": str(target),
        }
    candidates = existing_authority_candidates(root)
    if candidates:
        return 2, {
            "status": "existing_system_detected",
            "message": "Reuse the existing authority files; no new system was created.",
            "candidates": candidates,
        }

    try:
        payload = v2.initialize(root)
    except Exception as exc:
        return 2, {"status": "fail", "error": f"{type(exc).__name__}: {exc}"}
    return 0, payload


def command_migrate(root: Path, apply: bool) -> dict[str, object]:
    with update_lock(root):
        format_name = detect_format(root)
        if format_name == "eventlog-v2":
            if apply:
                snapshot = v2.sync(root, repair=True)
                revision = snapshot["revision"]
            else:
                health = v2.check(root, deep=False)
                if health["status"] != "pass":
                    raise ContinuityError(
                        "existing eventlog-v2 is invalid: "
                        + "; ".join(str(item) for item in health["failures"])
                    )
                revision = health["revision"]
            history_path = root / TARGET_DIR / "HISTORY.md"
            cleanup_required = history_path.exists() or history_path.is_symlink()
            cleaned = False
            if apply and cleanup_required:
                if not history_path.is_file() or history_path.is_symlink():
                    raise ContinuityError(
                        "legacy HISTORY.md cleanup target is not a safe regular file"
                    )
                history_path.unlink()
                cleanup_required = False
                cleaned = True
            return {
                "status": "migration_recovered" if cleaned else "already_migrated",
                "format": "eventlog-v2",
                "revision": revision,
                "cleanup_required": cleanup_required,
            }
        texts = read_texts(root)
        health = check_texts(texts)
        blocking = [
            str(failure)
            for failure in health["failures"]
            if "contains deprecated prescriptive field" not in str(failure)
        ]
        if blocking:
            raise ContinuityError(
                "cannot migrate invalid markdown-v1 records: " + "; ".join(blocking)
            )
        payload = v2.write_migration(
            root,
            legacy_state_from_texts(texts),
            parse_history(texts["HISTORY.md"]),
            apply=apply,
        )
        payload["warnings"] = health["warnings"]
        return payload


def read_transaction(args: argparse.Namespace) -> object:
    raw = args.transaction if args.transaction is not None else sys.stdin.read()
    if not raw.strip():
        raise ContinuityError("checkpoint requires one JSON transaction on stdin")
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ContinuityError(f"invalid checkpoint JSON: {exc}") from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Maintain canonical Never Lose Progress continuity records"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("init", "sync", "check", "report", "history", "migrate"):
        command = commands.add_parser(name)
        command.add_argument("--root", default=".", help="project root")
        if name != "report":
            command.add_argument(
                "--pretty", action="store_true", help="pretty JSON output"
            )
        if name == "check":
            command.add_argument(
                "--deep", action="store_true", help="scan the complete event log"
            )
        if name == "sync":
            command.add_argument(
                "--read-only",
                action="store_true",
                help="inspect canonical state without repairing files",
            )
        if name == "history":
            command.add_argument(
                "--limit", type=int, default=20, help="number of recent events"
            )
        if name == "migrate":
            command.add_argument(
                "--apply", action="store_true", help="apply the v1 to v2 migration"
            )
    checkpoint_command = commands.add_parser("checkpoint")
    checkpoint_command.add_argument("--root", default=".", help="project root")
    checkpoint_command.add_argument(
        "--transaction", help="JSON transaction; stdin is preferred"
    )
    checkpoint_command.add_argument(
        "--pretty", action="store_true", help="pretty JSON output"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = build_parser()
    args = parser.parse_args(argv)
    pretty = bool(getattr(args, "pretty", False))
    try:
        root = regular_root(args.root)
        if args.command == "init":
            code, payload = command_init(root)
            emit(payload, pretty)
            return code
        if args.command == "check":
            format_name = detect_format(root)
            if format_name == "eventlog-v2":
                payload = v2.check(root, deep=bool(args.deep))
            else:
                texts = read_texts(root)
                payload = check_texts(texts)
                payload["format"] = "markdown-v1"
                payload["revision"] = revision_for(texts)
            emit(payload, pretty)
            return 0 if payload["status"] == "pass" else 2
        if args.command == "sync":
            format_name = detect_format(root)
            if format_name == "eventlog-v2":
                if args.read_only:
                    payload = v2.sync(root, repair=False)
                else:
                    with update_lock(root):
                        payload = v2.sync(root, repair=True)
            else:
                payload = build_sync_payload(read_texts(root))
                payload["read_only"] = bool(args.read_only)
                warnings = payload.setdefault("warnings", [])
                assert isinstance(warnings, list)
                warnings.append(
                    "markdown-v1 is read-only; run migrate --apply before checkpoint"
                )
            emit(payload, pretty)
            return 0 if payload["status"] == "ok" else 2
        if args.command == "checkpoint":
            payload = checkpoint(root, read_transaction(args))
            emit(payload, pretty)
            return 0
        if args.command == "report":
            if detect_format(root) == "eventlog-v2":
                print(v2.render_report(root), end="")
            else:
                print(render_report(root, read_texts(root)), end="")
            return 0
        if args.command == "history":
            if args.limit < 1:
                raise ContinuityError("history --limit must be at least 1")
            if detect_format(root) != "eventlog-v2":
                raise ContinuityError(
                    "history tail reads require eventlog-v2; run migrate --apply"
                )
            emit(v2.recent_history(root, args.limit), pretty)
            return 0
        if args.command == "migrate":
            emit(command_migrate(root, apply=bool(args.apply)), pretty)
            return 0
        raise ContinuityError(f"unsupported command: {args.command}")
    except (ContinuityError, v2.V2Error) as exc:
        emit({"status": "fail", "error": str(exc)}, pretty)
        return 2
    except (OSError, UnicodeError) as exc:
        emit(
            {"status": "fail", "error": f"{type(exc).__name__}: {exc}"},
            pretty,
        )
        return 2


if __name__ == "__main__":
    sys.exit(main())
