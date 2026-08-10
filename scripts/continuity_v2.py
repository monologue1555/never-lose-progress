#!/usr/bin/env python3
"""Event-log v2 storage and recovery for Never Lose Progress."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import tempfile
from datetime import date, datetime
from pathlib import Path


TARGET_DIR = ".project-continuity"
EVENTS_FILE = "EVENTS.jsonl"
VIEW_FILES = ("CURRENT.md", "ROADMAP.md", "ROUTES.md")
SCHEMA_VERSION = 2
READ_BLOCK_BYTES = 64 * 1024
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


class V2Error(Exception):
    """A user-correctable event-log error."""


def canonical_json(value: object) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def sha256_text(value: str) -> str:
    return "sha256:" + hashlib.sha256(value.encode("utf-8")).hexdigest()


def record_checksum(record: dict[str, object]) -> str:
    payload = {key: value for key, value in record.items() if key != "checksum"}
    return sha256_text(canonical_json(payload))


def add_checksum(record: dict[str, object]) -> dict[str, object]:
    result = dict(record)
    result["checksum"] = record_checksum(result)
    return result


def event_revision(
    sequence: int,
    previous_revision: str | None,
    transaction_id: str,
    event: dict[str, object],
    state: dict[str, object] | None,
) -> str:
    return sha256_text(
        canonical_json(
            {
                "sequence": sequence,
                "previous_revision": previous_revision,
                "transaction_id": transaction_id,
                "event": event,
                "state": state,
            }
        )
    )


def make_record(
    *,
    sequence: int,
    previous_revision: str | None,
    transaction_id: str,
    kind: str,
    event: dict[str, object],
    state: dict[str, object] | None,
    timestamp: str | None = None,
) -> dict[str, object]:
    revision = event_revision(sequence, previous_revision, transaction_id, event, state)
    record: dict[str, object] = {
        "schema_version": SCHEMA_VERSION,
        "sequence": sequence,
        "timestamp": timestamp or datetime.now().astimezone().isoformat(),
        "kind": kind,
        "transaction_id": transaction_id,
        "previous_revision": previous_revision,
        "revision": revision,
        "event": event,
        "state": state,
    }
    return add_checksum(record)


def validate_record(record: object, require_state: bool = False) -> list[str]:
    failures: list[str] = []
    if not isinstance(record, dict):
        return ["event record is not an object"]
    if record.get("schema_version") != SCHEMA_VERSION:
        failures.append("event record has an unsupported schema version")
    if not isinstance(record.get("sequence"), int) or int(record["sequence"]) < 1:
        failures.append("event record has an invalid sequence")
    for field in ("timestamp", "kind", "transaction_id", "revision", "checksum"):
        if not isinstance(record.get(field), str) or not str(record[field]).strip():
            failures.append(f"event record has an invalid {field}")
    if record.get("previous_revision") is not None and not isinstance(
        record.get("previous_revision"), str
    ):
        failures.append("event record has an invalid previous_revision")
    if not isinstance(record.get("event"), dict):
        failures.append("event record has an invalid event payload")
    if require_state and not isinstance(record.get("state"), dict):
        failures.append("latest event record has no materialized state")
    if isinstance(record.get("checksum"), str):
        if record_checksum(record) != record["checksum"]:
            failures.append("event record checksum mismatch")
    if (
        isinstance(record.get("sequence"), int)
        and isinstance(record.get("transaction_id"), str)
        and isinstance(record.get("event"), dict)
        and isinstance(record.get("revision"), str)
    ):
        expected_revision = event_revision(
            int(record["sequence"]),
            record.get("previous_revision")
            if isinstance(record.get("previous_revision"), str)
            else None,
            str(record["transaction_id"]),
            record["event"],
            record.get("state") if isinstance(record.get("state"), dict) else None,
        )
        if expected_revision != record["revision"]:
            failures.append("event record revision mismatch")
    return failures


def initial_state(today: str) -> dict[str, object]:
    return {
        "current": {
            "updated": today,
            "milestone": "M0",
            "checkpoint": "continuity system initialized",
            "verified_route": None,
            "outcome": "The project continuity system exists; the project baseline still needs confirmation.",
            "completion_locks": [
                {
                    "item": "Continuity system",
                    "status": "completed_locked",
                    "evidence": ".project-continuity/",
                }
            ],
            "facts": ["No project-specific completion claim has been recorded yet."],
            "blocker": None,
            "decision": None,
            "evidence": [".project-continuity/"],
        },
        "roadmap": {
            "north_star": "Define the final project outcome and its claim boundary.",
            "critical_path": ["M0", "M1"],
            "milestones": [
                {
                    "id": "M0",
                    "title": "Establish project baseline",
                    "status": "in_progress",
                    "dependencies": [],
                    "definition_of_done": [
                        "The north star is explicit.",
                        "The current checkpoint is supported by evidence.",
                        "The first deliverable has an observable definition of done.",
                    ],
                    "evidence": ["pending"],
                },
                {
                    "id": "M1",
                    "title": "Deliver the first verified outcome",
                    "status": "not_started",
                    "dependencies": ["M0"],
                    "definition_of_done": [
                        "Define an observable completion condition."
                    ],
                    "evidence": ["pending"],
                },
            ],
            "decision_gates": [
                {
                    "id": "D1",
                    "needed_before": "M1",
                    "owner": "project owner",
                    "status": "pending",
                }
            ],
        },
        "routes": [],
    }


def _is_nonempty_string(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_string_list(value: object, allow_empty: bool = True) -> bool:
    return (
        isinstance(value, list)
        and (allow_empty or bool(value))
        and all(_is_nonempty_string(item) for item in value)
    )


def validate_state(state: object) -> list[str]:
    failures: list[str] = []
    if not isinstance(state, dict):
        return ["state is not an object"]
    current = state.get("current")
    roadmap = state.get("roadmap")
    routes = state.get("routes")
    if not isinstance(current, dict):
        failures.append("state has no current object")
        return failures
    if not isinstance(roadmap, dict):
        failures.append("state has no roadmap object")
        return failures
    if not isinstance(routes, list):
        failures.append("state has no routes list")
        return failures

    for field in ("updated", "milestone", "checkpoint", "outcome"):
        if not _is_nonempty_string(current.get(field)):
            failures.append(f"current state has an invalid {field}")
    try:
        if date.fromisoformat(str(current.get("updated"))) > date.today():
            failures.append("current state date is in the future")
    except ValueError:
        failures.append("current state date is invalid")
    if current.get("verified_route") is not None and not _is_nonempty_string(
        current.get("verified_route")
    ):
        failures.append("current state has an invalid verified_route")
    for field in ("facts", "evidence"):
        if not _is_string_list(current.get(field)):
            failures.append(f"current state has an invalid {field} list")
    for field in ("blocker", "decision"):
        if current.get(field) is not None and not _is_nonempty_string(
            current.get(field)
        ):
            failures.append(f"current state has an invalid {field}")

    locks = current.get("completion_locks")
    lock_ids: set[str] = set()
    if not isinstance(locks, list):
        failures.append("current state has no completion_locks list")
    else:
        for lock in locks:
            if not isinstance(lock, dict):
                failures.append("completion lock is not an object")
                continue
            item = lock.get("item")
            if not _is_nonempty_string(item):
                failures.append("completion lock has an invalid item")
                continue
            if str(item) in lock_ids:
                failures.append(f"duplicate completion lock: {item}")
            lock_ids.add(str(item))
            if lock.get("status") not in STATUS_VALUES:
                failures.append(f"completion lock has an invalid status: {item}")
            if not _is_nonempty_string(lock.get("evidence")):
                failures.append(f"completion lock has no evidence: {item}")

    if not _is_nonempty_string(roadmap.get("north_star")):
        failures.append("roadmap has an invalid north_star")
    milestones = roadmap.get("milestones")
    milestone_map: dict[str, dict[str, object]] = {}
    if not isinstance(milestones, list) or not milestones:
        failures.append("roadmap has no milestones")
    else:
        for milestone in milestones:
            if not isinstance(milestone, dict):
                failures.append("roadmap milestone is not an object")
                continue
            milestone_id = milestone.get("id")
            if not _is_nonempty_string(milestone_id) or not re.fullmatch(
                r"M[0-9A-Za-z_.-]+", str(milestone_id)
            ):
                failures.append("roadmap milestone has an invalid ID")
                continue
            if str(milestone_id) in milestone_map:
                failures.append(f"duplicate milestone ID: {milestone_id}")
            milestone_map[str(milestone_id)] = milestone
            if not _is_nonempty_string(milestone.get("title")):
                failures.append(f"milestone has no title: {milestone_id}")
            if milestone.get("status") not in STATUS_VALUES:
                failures.append(f"milestone has an invalid status: {milestone_id}")
            for field in ("dependencies", "definition_of_done", "evidence"):
                allow_empty = field == "dependencies"
                if not _is_string_list(milestone.get(field), allow_empty=allow_empty):
                    failures.append(f"milestone has an invalid {field}: {milestone_id}")

    for milestone_id, milestone in milestone_map.items():
        for dependency in milestone.get("dependencies", []):
            if dependency not in milestone_map:
                failures.append(
                    f"milestone {milestone_id} depends on unknown milestone: {dependency}"
                )

    current_milestone = current.get("milestone")
    if current_milestone not in milestone_map:
        failures.append(f"current milestone is unknown: {current_milestone}")
    critical_path = roadmap.get("critical_path")
    if not _is_string_list(critical_path, allow_empty=False):
        failures.append("roadmap has an invalid critical_path")
    elif len(critical_path) != len(set(critical_path)):
        failures.append("roadmap critical_path contains duplicate milestones")
    else:
        for milestone_id in critical_path:
            if milestone_id not in milestone_map:
                failures.append(
                    f"roadmap critical_path references unknown milestone: {milestone_id}"
                )

    gates = roadmap.get("decision_gates")
    gate_ids: set[str] = set()
    if not isinstance(gates, list):
        failures.append("roadmap has no decision_gates list")
    else:
        for gate in gates:
            if not isinstance(gate, dict):
                failures.append("decision gate is not an object")
                continue
            gate_id = gate.get("id")
            if not _is_nonempty_string(gate_id):
                failures.append("decision gate has an invalid ID")
                continue
            if str(gate_id) in gate_ids:
                failures.append(f"duplicate decision gate: {gate_id}")
            gate_ids.add(str(gate_id))
            for field in ("needed_before", "owner", "status"):
                if not _is_nonempty_string(gate.get(field)):
                    failures.append(f"decision gate {gate_id} has an invalid {field}")
            if gate.get("needed_before") not in milestone_map:
                failures.append(
                    f"decision gate {gate_id} references unknown milestone: {gate.get('needed_before')}"
                )

    route_map: dict[str, dict[str, object]] = {}
    for route in routes:
        if not isinstance(route, dict):
            failures.append("route is not an object")
            continue
        route_id = route.get("id")
        if not _is_nonempty_string(route_id):
            failures.append("route has an invalid ID")
            continue
        if str(route_id) in route_map:
            failures.append(f"duplicate route ID: {route_id}")
        route_map[str(route_id)] = route
        if route.get("status") not in ROUTE_STATUS_VALUES:
            failures.append(f"route has an invalid status: {route_id}")
        for field in ("title", "applies_to"):
            if not _is_nonempty_string(route.get(field)):
                failures.append(f"route {route_id} has an invalid {field}")
        for field in (
            "prerequisites",
            "canonical_sequence",
            "expected_outputs",
            "verification",
            "stop_conditions",
            "invalidation_conditions",
            "last_successful_evidence",
        ):
            if not _is_string_list(route.get(field)):
                failures.append(f"route {route_id} has an invalid {field}")
        if route.get("status") == "verified":
            for field in (
                "canonical_sequence",
                "expected_outputs",
                "verification",
                "stop_conditions",
                "invalidation_conditions",
                "last_successful_evidence",
            ):
                if not route.get(field):
                    failures.append(f"verified route {route_id} requires {field}")

    verified_route = current.get("verified_route")
    if verified_route is not None:
        if verified_route not in route_map:
            failures.append(f"current verified route is unknown: {verified_route}")
        elif route_map[str(verified_route)].get("status") != "verified":
            failures.append(f"current route is not verified: {verified_route}")

    serialized = canonical_json(state)
    for label, pattern in SECRET_PATTERNS.items():
        if pattern.search(serialized):
            failures.append(f"state contains a possible secret: {label}")
    return sorted(set(failures))


def escape_cell(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ").strip()


def render_bullets(values: list[str], empty: str = "none") -> str:
    return "\n".join(f"- {value}" for value in values) if values else f"- {empty}"


def render_current(state: dict[str, object]) -> str:
    current = state["current"]
    assert isinstance(current, dict)
    locks = current["completion_locks"]
    assert isinstance(locks, list)
    lock_lines = ["| Item | Status | Evidence |", "|---|---|---|"]
    for lock in locks:
        assert isinstance(lock, dict)
        lock_lines.append(
            f"| {escape_cell(lock['item'])} | {escape_cell(lock['status'])} | {escape_cell(lock['evidence'])} |"
        )
    facts = current["facts"]
    evidence = current["evidence"]
    assert isinstance(facts, list)
    assert isinstance(evidence, list)
    blocker = [str(current["blocker"])] if current.get("blocker") else []
    decision = [str(current["decision"])] if current.get("decision") else []
    route = current.get("verified_route") or "none"
    return f"""# Project Current State

Updated: {current["updated"]}
Current milestone: {current["milestone"]}
Current checkpoint: {current["checkpoint"]}
Verified route: {route}

## Outcome

{current["outcome"]}

## Completion locks

{chr(10).join(lock_lines)}

## Current facts

{render_bullets([str(item) for item in facts])}

## Active blocker

{render_bullets(blocker)}

## Decision needed

{render_bullets(decision)}

## Evidence

{render_bullets([str(item) for item in evidence])}
"""


def render_roadmap(state: dict[str, object]) -> str:
    roadmap = state["roadmap"]
    assert isinstance(roadmap, dict)
    critical_path = roadmap["critical_path"]
    milestones = roadmap["milestones"]
    gates = roadmap["decision_gates"]
    assert isinstance(critical_path, list)
    assert isinstance(milestones, list)
    assert isinstance(gates, list)
    lines = [
        "# Project Roadmap",
        "",
        "## North star",
        "",
        str(roadmap["north_star"]),
        "",
        "## Critical path",
        "",
        " → ".join(str(item) for item in critical_path),
        "",
    ]
    for milestone in milestones:
        assert isinstance(milestone, dict)
        dependencies = milestone["dependencies"]
        definition = milestone["definition_of_done"]
        evidence = milestone["evidence"]
        assert isinstance(dependencies, list)
        assert isinstance(definition, list)
        assert isinstance(evidence, list)
        lines.extend(
            [
                f"## {milestone['id']} — {milestone['title']}",
                "",
                f"Status: {milestone['status']}",
                f"Dependencies: {', '.join(str(item) for item in dependencies) if dependencies else 'none'}",
                "Definition of done:",
                render_bullets([str(item) for item in definition], empty="pending"),
                "Evidence:",
                render_bullets([str(item) for item in evidence], empty="pending"),
                "",
            ]
        )
    lines.extend(
        [
            "## Decision gates",
            "",
            "| Gate | Needed before | Owner | Status |",
            "|---|---|---|---|",
        ]
    )
    for gate in gates:
        assert isinstance(gate, dict)
        lines.append(
            f"| {escape_cell(gate['id'])} | {escape_cell(gate['needed_before'])} | {escape_cell(gate['owner'])} | {escape_cell(gate['status'])} |"
        )
    return "\n".join(lines).rstrip() + "\n"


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


def render_routes(state: dict[str, object]) -> str:
    routes = state["routes"]
    assert isinstance(routes, list)
    header = """# Verified Success Routes

> Record only routes proven by real execution. Plans and dry runs remain candidates.
"""
    if not routes:
        return header + "\nNo route has been verified yet.\n"
    return (
        header
        + "\n"
        + "\n".join(
            render_route(route).rstrip() for route in routes if isinstance(route, dict)
        )
        + "\n"
    )


def render_views(state: dict[str, object]) -> dict[str, str]:
    failures = validate_state(state)
    if failures:
        raise V2Error("invalid state: " + "; ".join(failures))
    return {
        "CURRENT.md": render_current(state),
        "ROADMAP.md": render_roadmap(state),
        "ROUTES.md": render_routes(state),
    }


def _find_previous_newline(handle, end: int) -> int | None:
    position = end
    while position > 0:
        start = max(0, position - READ_BLOCK_BYTES)
        handle.seek(start)
        chunk = handle.read(position - start)
        index = chunk.rfind(b"\n")
        if index >= 0:
            return start + index
        position = start
    return None


def tail_complete_lines(path: Path, limit: int) -> tuple[list[bytes], int, int]:
    if limit < 1:
        raise V2Error("history limit must be positive")
    size = path.stat().st_size
    if size == 0:
        raise V2Error("event log is empty")
    with path.open("rb") as handle:
        newline = _find_previous_newline(handle, size)
        if newline is None:
            raise V2Error("event log has no complete record")
        committed_end = newline + 1
        position = committed_end
        chunks: list[bytes] = []
        newline_count = 0
        while position > 0 and newline_count <= limit:
            start = max(0, position - READ_BLOCK_BYTES)
            handle.seek(start)
            chunk = handle.read(position - start)
            chunks.append(chunk)
            newline_count += chunk.count(b"\n")
            position = start
        data = b"".join(reversed(chunks))
    lines = [line for line in data.splitlines() if line.strip()]
    return lines[-limit:], committed_end, size


def decode_record(raw: bytes) -> dict[str, object]:
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise V2Error(f"invalid event record: {exc}") from exc
    failures = validate_record(value)
    if failures:
        raise V2Error("invalid event record: " + "; ".join(failures))
    assert isinstance(value, dict)
    return value


def scan_event_log(
    path: Path, collect: bool = False
) -> tuple[dict[str, object] | None, int, list[str], int, list[dict[str, object]]]:
    failures: list[str] = []
    records: list[dict[str, object]] = []
    last: dict[str, object] | None = None
    valid_end = 0
    expected_sequence = 1
    previous_revision: str | None = None
    with path.open("rb") as handle:
        while True:
            raw = handle.readline()
            if not raw:
                break
            if not raw.endswith(b"\n"):
                failures.append("event log has an incomplete trailing record")
                break
            if not raw.strip():
                valid_end = handle.tell()
                continue
            try:
                record = decode_record(raw.rstrip(b"\r\n"))
            except V2Error as exc:
                failures.append(str(exc))
                break
            if record.get("sequence") != expected_sequence:
                failures.append(
                    f"event sequence mismatch: expected {expected_sequence}, got {record.get('sequence')}"
                )
                break
            if record.get("previous_revision") != previous_revision:
                failures.append(
                    f"event revision chain mismatch at sequence {expected_sequence}"
                )
                break
            previous_revision = str(record["revision"])
            expected_sequence += 1
            last = record
            valid_end = handle.tell()
            if collect:
                records.append(record)
    if last is not None and not isinstance(last.get("state"), dict):
        failures.append("latest event record has no materialized state")
    return last, expected_sequence - 1, failures, valid_end, records


def load_latest_record(
    root: Path,
    repair_tail: bool,
    allow_incomplete_tail: bool = False,
) -> tuple[dict[str, object], bool]:
    path = root / TARGET_DIR / EVENTS_FILE
    if not path.is_file() or path.is_symlink():
        raise V2Error("event log is missing or unsafe")
    recovered_tail = False
    try:
        lines, committed_end, size = tail_complete_lines(path, 1)
        if not lines:
            raise V2Error("event log has no complete record")
        record = decode_record(lines[-1])
        failures = validate_record(record, require_state=True)
        if failures:
            raise V2Error("invalid latest event: " + "; ".join(failures))
        if committed_end != size:
            if not repair_tail:
                if allow_incomplete_tail:
                    return record, True
                raise V2Error("event log has an incomplete trailing record")
            with path.open("r+b") as handle:
                handle.truncate(committed_end)
                handle.flush()
                os.fsync(handle.fileno())
            recovered_tail = True
        return record, recovered_tail
    except V2Error:
        if not repair_tail:
            raise
        last, _, failures, valid_end, _ = scan_event_log(path)
        if last is None:
            raise V2Error("event log has no recoverable record")
        if failures or valid_end != path.stat().st_size:
            with path.open("r+b") as handle:
                handle.truncate(valid_end)
                handle.flush()
                os.fsync(handle.fileno())
            recovered_tail = True
        state_failures = validate_record(last, require_state=True)
        if state_failures:
            raise V2Error(
                "event log has no recoverable state: " + "; ".join(state_failures)
            )
        return last, recovered_tail


def _write_atomic(path: Path, content: str) -> None:
    descriptor, raw_path = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    temporary = Path(raw_path)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def repair_views(root: Path, state: dict[str, object]) -> list[str]:
    continuity = root / TARGET_DIR
    expected = render_views(state)
    recovered: list[str] = []
    for name, content in expected.items():
        path = continuity / name
        actual: str | None = None
        if path.is_file() and not path.is_symlink():
            try:
                actual = path.read_text(encoding="utf-8")
            except (OSError, UnicodeError):
                actual = None
        if actual != content:
            _write_atomic(path, content)
            recovered.append(name)
            if (
                os.environ.get("NLP_TEST_FAILPOINT") == "after_first_view"
                and len(recovered) == 1
            ):
                raise V2Error("injected failure after first view replacement")
    return recovered


def view_failures(root: Path, state: dict[str, object]) -> list[str]:
    continuity = root / TARGET_DIR
    failures: list[str] = []
    for name, content in render_views(state).items():
        path = continuity / name
        if not path.is_file() or path.is_symlink():
            failures.append(f"derived view is missing or unsafe: {name}")
            continue
        try:
            if path.read_text(encoding="utf-8") != content:
                failures.append(f"derived view does not match the event log: {name}")
        except (OSError, UnicodeError) as exc:
            failures.append(f"cannot read derived view {name}: {exc}")
    return failures


def append_record(path: Path, record: dict[str, object]) -> None:
    line = canonical_json(record).encode("utf-8") + b"\n"
    with path.open("ab") as handle:
        handle.write(line)
        handle.flush()
        os.fsync(handle.fileno())


def initialize(root: Path) -> dict[str, object]:
    continuity = root / TARGET_DIR
    state = initial_state(date.today().isoformat())
    event = {
        "title": "Continuity system initialized",
        "goal": "Establish durable project continuity",
        "result": "Created the current state, roadmap, event log, and route registry",
        "evidence": [".project-continuity/"],
        "failure_or_decision": None,
        "cost": "not recorded",
        "checkpoint": "continuity system initialized",
    }
    record = make_record(
        sequence=1,
        previous_revision=None,
        transaction_id="system:init",
        kind="init",
        event=event,
        state=state,
    )
    continuity.mkdir(mode=0o755)
    created: list[str] = []
    try:
        events_path = continuity / EVENTS_FILE
        with events_path.open("xb") as handle:
            handle.write(canonical_json(record).encode("utf-8") + b"\n")
            handle.flush()
            os.fsync(handle.fileno())
        created.append(events_path.relative_to(root).as_posix())
        for name, content in render_views(state).items():
            path = continuity / name
            with path.open("x", encoding="utf-8", newline="\n") as handle:
                handle.write(content)
            created.append(path.relative_to(root).as_posix())
    except Exception:
        for name in (EVENTS_FILE, *VIEW_FILES):
            path = continuity / name
            if path.is_file() and not path.is_symlink():
                path.unlink()
        if continuity.is_dir() and not any(continuity.iterdir()):
            continuity.rmdir()
        raise
    return {
        "status": "created",
        "format": "eventlog-v2",
        "root": str(root),
        "continuity_root": str(continuity),
        "files": created,
        "revision": record["revision"],
    }


def _current_milestone(state: dict[str, object]) -> dict[str, object]:
    current = state["current"]
    roadmap = state["roadmap"]
    assert isinstance(current, dict)
    assert isinstance(roadmap, dict)
    milestones = roadmap["milestones"]
    assert isinstance(milestones, list)
    return next(
        milestone
        for milestone in milestones
        if isinstance(milestone, dict) and milestone["id"] == current["milestone"]
    )


def _verified_route(state: dict[str, object]) -> dict[str, object] | None:
    current = state["current"]
    routes = state["routes"]
    assert isinstance(current, dict)
    assert isinstance(routes, list)
    route_id = current.get("verified_route")
    return next(
        (
            route
            for route in routes
            if isinstance(route, dict) and route["id"] == route_id
        ),
        None,
    )


def sync(root: Path, repair: bool = True) -> dict[str, object]:
    record, tail_recovery = load_latest_record(
        root,
        repair_tail=repair,
        allow_incomplete_tail=not repair,
    )
    state = record["state"]
    assert isinstance(state, dict)
    failures = validate_state(state)
    if failures:
        raise V2Error("invalid latest state: " + "; ".join(failures))
    recovered_views = repair_views(root, state) if repair else []
    recovery_issues = [] if repair else view_failures(root, state)
    if not repair and tail_recovery:
        recovery_issues.insert(0, "event log has an incomplete trailing record")
    current = state["current"]
    roadmap = state["roadmap"]
    assert isinstance(current, dict)
    assert isinstance(roadmap, dict)
    event = record["event"]
    assert isinstance(event, dict)
    milestones = roadmap["milestones"]
    routes = state["routes"]
    assert isinstance(milestones, list)
    assert isinstance(routes, list)
    return {
        "status": "ok",
        "format": "eventlog-v2",
        "revision": record["revision"],
        "updated": current["updated"],
        "milestone": _current_milestone(state),
        "roadmap": {
            "north_star": roadmap["north_star"],
            "critical_path": roadmap["critical_path"],
            "decision_gates": roadmap["decision_gates"],
            "milestone_count": len(milestones),
        },
        "checkpoint": current["checkpoint"],
        "verified_route": _verified_route(state),
        "completion_locks": current["completion_locks"],
        "blocker": current.get("blocker"),
        "decision": current.get("decision"),
        "latest_event": event,
        "evidence": current["evidence"],
        "record_health": {
            "milestones": len(milestones),
            "routes": len(routes),
            "history_entries": record["sequence"],
        },
        "read_only": not repair,
        "recovery_required": bool(recovery_issues),
        "recovery_issues": recovery_issues,
        "recovered_views": recovered_views,
        "recovered_log_tail": tail_recovery if repair else False,
        "warnings": [
            f"read-only sync did not repair: {issue}" for issue in recovery_issues
        ],
    }


def _upsert_by_id(items: list[dict[str, object]], update: dict[str, object]) -> None:
    for index, item in enumerate(items):
        if item.get("id") == update.get("id"):
            merged = dict(item)
            merged.update(update)
            items[index] = merged
            return
    items.append(copy.deepcopy(update))


def apply_transaction(
    state: dict[str, object], transaction: dict[str, object]
) -> dict[str, object]:
    result = copy.deepcopy(state)
    current = result["current"]
    roadmap = result["roadmap"]
    routes = result["routes"]
    assert isinstance(current, dict)
    assert isinstance(roadmap, dict)
    assert isinstance(routes, list)
    provided = transaction.get("provided")
    assert isinstance(provided, set)
    current["updated"] = date.today().isoformat()
    current["checkpoint"] = transaction["checkpoint"]
    current["outcome"] = transaction.get("outcome", transaction["result"])
    if "milestone" in provided:
        current["milestone"] = transaction["milestone"]
    if "verified_route" in provided:
        route_value = transaction["verified_route"]
        current["verified_route"] = None if route_value == "none" else route_value
    if "evidence" in provided:
        current["evidence"] = list(transaction.get("evidence", []))
    if "blocker" in provided:
        current["blocker"] = transaction.get("blocker")
    if "decision" in provided:
        current["decision"] = transaction.get("decision")
    facts = current["facts"]
    assert isinstance(facts, list)
    if "facts_remove" in provided:
        removals = set(transaction.get("facts_remove", []))
        facts[:] = [fact for fact in facts if fact not in removals]
    if "facts_add" in provided:
        for fact in transaction.get("facts_add", []):
            if fact not in facts:
                facts.append(fact)
    locks = current["completion_locks"]
    assert isinstance(locks, list)
    for update in transaction.get("completion_locks", []):
        assert isinstance(update, dict)
        existing = next(
            (
                index
                for index, lock in enumerate(locks)
                if isinstance(lock, dict) and lock.get("item") == update.get("item")
            ),
            None,
        )
        if existing is None:
            locks.append(copy.deepcopy(update))
        else:
            locks[existing] = copy.deepcopy(update)

    milestones = roadmap["milestones"]
    assert isinstance(milestones, list)
    for update in transaction.get("milestone_updates", []):
        assert isinstance(update, dict)
        target = next(
            (
                milestone
                for milestone in milestones
                if isinstance(milestone, dict)
                and milestone.get("id") == update.get("id")
            ),
            None,
        )
        if target is None:
            raise V2Error(
                f"milestone update targets an unknown milestone: {update.get('id')}"
            )
        target.update(copy.deepcopy(update))

    roadmap_patch = transaction.get("roadmap")
    if isinstance(roadmap_patch, dict):
        if "north_star" in roadmap_patch:
            roadmap["north_star"] = roadmap_patch["north_star"]
        if "critical_path" in roadmap_patch:
            roadmap["critical_path"] = list(roadmap_patch["critical_path"])
        remove_ids = set(roadmap_patch.get("milestone_remove", []))
        if remove_ids:
            milestones[:] = [
                milestone
                for milestone in milestones
                if not isinstance(milestone, dict)
                or milestone.get("id") not in remove_ids
            ]
        for update in roadmap_patch.get("milestone_upserts", []):
            assert isinstance(update, dict)
            existing = next(
                (
                    milestone
                    for milestone in milestones
                    if isinstance(milestone, dict)
                    and milestone.get("id") == update.get("id")
                ),
                None,
            )
            if existing is None:
                required = {
                    "id",
                    "title",
                    "status",
                    "dependencies",
                    "definition_of_done",
                    "evidence",
                }
                missing = required - set(update)
                if missing:
                    raise V2Error(
                        f"new milestone {update.get('id')} is missing fields: {sorted(missing)}"
                    )
                milestones.append(copy.deepcopy(update))
            else:
                existing.update(copy.deepcopy(update))
        gates = roadmap["decision_gates"]
        assert isinstance(gates, list)
        remove_gates = set(roadmap_patch.get("decision_gate_remove", []))
        if remove_gates:
            gates[:] = [
                gate
                for gate in gates
                if not isinstance(gate, dict) or gate.get("id") not in remove_gates
            ]
        for update in roadmap_patch.get("decision_gate_upserts", []):
            assert isinstance(update, dict)
            _upsert_by_id(gates, update)

    for route_update in transaction.get("route_updates", []):
        assert isinstance(route_update, dict)
        _upsert_by_id(routes, route_update)

    failures = validate_state(result)
    if failures:
        raise V2Error("checkpoint would create invalid state: " + "; ".join(failures))
    return result


def event_from_transaction(transaction: dict[str, object]) -> dict[str, object]:
    return {
        "title": transaction.get("history_title", transaction["checkpoint"]),
        "goal": transaction["goal"],
        "result": transaction["result"],
        "evidence": list(transaction.get("evidence", [])),
        "failure_or_decision": transaction.get("failure_or_decision"),
        "cost": transaction.get("cost", "not measured"),
        "checkpoint": transaction["checkpoint"],
    }


def checkpoint(root: Path, transaction: dict[str, object]) -> dict[str, object]:
    previous, recovered_tail = load_latest_record(root, repair_tail=True)
    previous_state = previous["state"]
    assert isinstance(previous_state, dict)
    recovered_before = repair_views(root, previous_state)
    transaction_id = str(transaction["transaction_id"])
    if previous.get("transaction_id") == transaction_id:
        return {
            "status": "already_applied",
            "format": "eventlog-v2",
            "transaction_id": transaction_id,
            "revision": previous["revision"],
            "changed": [],
            "recovered_views": recovered_before,
            "recovered_log_tail": recovered_tail,
        }
    if transaction["base_revision"] != previous["revision"]:
        _, _, scan_failures, _, records = scan_event_log(
            root / TARGET_DIR / EVENTS_FILE, collect=True
        )
        if not scan_failures and any(
            record.get("transaction_id") == transaction_id for record in records
        ):
            return {
                "status": "already_applied",
                "format": "eventlog-v2",
                "transaction_id": transaction_id,
                "revision": previous["revision"],
                "changed": [],
                "recovered_views": recovered_before,
                "recovered_log_tail": recovered_tail,
            }
        raise V2Error(
            f"revision conflict: expected {transaction['base_revision']}, actual {previous['revision']}"
        )
    new_state = apply_transaction(previous_state, transaction)
    event = event_from_transaction(transaction)
    record = make_record(
        sequence=int(previous["sequence"]) + 1,
        previous_revision=str(previous["revision"]),
        transaction_id=transaction_id,
        kind="checkpoint",
        event=event,
        state=new_state,
    )
    append_record(root / TARGET_DIR / EVENTS_FILE, record)
    if os.environ.get("NLP_TEST_FAILPOINT") == "after_event_append":
        raise V2Error("injected failure after event append")
    changed = repair_views(root, new_state)
    return {
        "status": "applied",
        "format": "eventlog-v2",
        "transaction_id": transaction_id,
        "revision": record["revision"],
        "changed": [EVENTS_FILE, *changed],
        "recovered_views": recovered_before,
        "recovered_log_tail": recovered_tail,
        "warnings": [],
    }


def recent_history(root: Path, limit: int) -> dict[str, object]:
    path = root / TARGET_DIR / EVENTS_FILE
    lines, _, _ = tail_complete_lines(path, limit)
    records = [decode_record(line) for line in lines]
    latest, _ = load_latest_record(root, repair_tail=False)
    events: list[dict[str, object]] = []
    for record in reversed(records):
        event = record["event"]
        assert isinstance(event, dict)
        events.append(
            {
                **event,
                "sequence": record["sequence"],
                "timestamp": record["timestamp"],
                "kind": record["kind"],
                "transaction_id": record["transaction_id"],
            }
        )
    return {
        "status": "ok",
        "format": "eventlog-v2",
        "total": latest["sequence"],
        "events": events,
    }


def check(root: Path, deep: bool) -> dict[str, object]:
    failures: list[str] = []
    warnings: list[str] = []
    latest: dict[str, object] | None = None
    if deep:
        latest, count, scan_failures, _, _ = scan_event_log(
            root / TARGET_DIR / EVENTS_FILE
        )
        failures.extend(scan_failures)
    else:
        try:
            latest, _ = load_latest_record(root, repair_tail=False)
            count = int(latest["sequence"])
        except V2Error as exc:
            failures.append(str(exc))
            count = 0
    if latest is not None and isinstance(latest.get("state"), dict):
        state = latest["state"]
        assert isinstance(state, dict)
        failures.extend(validate_state(state))
        failures.extend(view_failures(root, state))
    elif latest is None:
        failures.append("event log has no valid latest record")
    return {
        "status": "pass" if not failures else "fail",
        "format": "eventlog-v2",
        "revision": latest.get("revision") if latest else None,
        "history_entry_count": count,
        "failures": sorted(set(failures)),
        "warnings": warnings,
        "deep": deep,
    }


STATUS_DISPLAY = {
    "completed_locked": "✅ Completed",
    "completed_unbound": "✅ Completed (unbound)",
    "in_progress": "🟡 In progress",
    "blocked": "🔴 Blocked",
    "invalid_run": "🔴 Invalid run",
    "not_started": "⬜ Not started",
    "deferred": "⏸ Deferred",
}


def render_report(root: Path) -> str:
    record, _ = load_latest_record(root, repair_tail=False)
    state = record["state"]
    event = record["event"]
    assert isinstance(state, dict)
    assert isinstance(event, dict)
    current = state["current"]
    roadmap = state["roadmap"]
    routes = state["routes"]
    assert isinstance(current, dict)
    assert isinstance(roadmap, dict)
    assert isinstance(routes, list)
    milestones = roadmap["milestones"]
    gates = roadmap["decision_gates"]
    locks = current["completion_locks"]
    assert isinstance(milestones, list)
    assert isinstance(gates, list)
    assert isinstance(locks, list)
    milestone = _current_milestone(state)
    milestone_id = str(milestone["id"])
    milestone_status = str(milestone["status"])
    completed = sum(
        1
        for item in milestones
        if isinstance(item, dict) and item.get("status") == "completed_locked"
    )
    relevant_gates = [
        gate
        for gate in gates
        if isinstance(gate, dict)
        and gate.get("needed_before") == milestone_id
        and str(gate.get("status")).lower() != "completed"
    ]
    gate_text = (
        ", ".join(f"{gate['id']} {gate['status']}" for gate in relevant_gates) or "none"
    )
    lines = [
        f"# {root.name} current progress",
        "",
        f"> {STATUS_DISPLAY.get(milestone_status, milestone_status)} — {milestone_id} at {current['checkpoint']}; last confirmed {current['updated']}.",
        "",
        "| Current stage | Progress | Status | Decision gate |",
        "|---|---:|---|---|",
        f"| {escape_cell(milestone_id)} | {completed}/{len(milestones)} milestones | {STATUS_DISPLAY.get(milestone_status, milestone_status)} | {escape_cell(gate_text)} |",
        "",
        "**Completed and locked**",
        "",
        "| Locked work | Status | Evidence |",
        "|---|---|---|",
    ]
    for lock in locks:
        assert isinstance(lock, dict)
        lines.append(
            f"| {escape_cell(lock['item'])} | {STATUS_DISPLAY.get(str(lock['status']), str(lock['status']))} | {escape_cell(lock['evidence'])} |"
        )
    lines.extend(
        [
            "",
            "**Active checkpoint**",
            "",
            "| Item | Confirmed fact |",
            "|---|---|",
            f"| Last verified progress | {escape_cell(record['timestamp'])}: {escape_cell(current['checkpoint'])} |",
            f"| Evidence | {escape_cell('; '.join(str(item) for item in event.get('evidence', [])) or 'none')} |",
            f"| Blocker | {escape_cell(current.get('blocker') or 'none')} |",
            f"| Decision needed | {escape_cell(current.get('decision') or 'none')} |",
            "",
            "**Roadmap**",
            "",
            "| Milestone | Status | Dependencies | Definition of done |",
            "|---|---|---|---|",
        ]
    )
    for item in milestones:
        assert isinstance(item, dict)
        lines.append(
            f"| {escape_cell(item['id'])} | {STATUS_DISPLAY.get(str(item['status']), str(item['status']))} | {escape_cell(', '.join(str(value) for value in item['dependencies']) or 'none')} | {escape_cell('; '.join(str(value) for value in item['definition_of_done']))} |"
        )
    lines.extend(
        [
            "",
            "**Continuity records**",
            "",
            "| Record | Status |",
            "|---|---|",
            "| Current state | ✅ Event-backed |",
            f"| Roadmap | ✅ {len(milestones)} milestones |",
            f"| History | ✅ {record['sequence']} events |",
            f"| Verified routes | ✅ {len(routes)} recorded |",
            "",
            f"Last verified boundary: {current['checkpoint']}.",
        ]
    )
    return "\n".join(lines) + "\n"


def write_migration(
    root: Path,
    state: dict[str, object],
    legacy_events: list[dict[str, str]],
    apply: bool,
) -> dict[str, object]:
    failures = validate_state(state)
    if failures:
        raise V2Error("cannot migrate invalid legacy state: " + "; ".join(failures))
    payload = {
        "status": "dry_run",
        "from": "markdown-v1",
        "to": "eventlog-v2",
        "history_entries": len(legacy_events),
        "remove": [".project-continuity/HISTORY.md"],
        "create": [".project-continuity/EVENTS.jsonl"],
    }
    if not apply:
        return payload
    continuity = root / TARGET_DIR
    events_path = continuity / EVENTS_FILE
    if events_path.exists() or events_path.is_symlink():
        raise V2Error("event log already exists; migration refused")
    chronological = list(reversed(legacy_events))
    records: list[dict[str, object]] = []
    previous_revision: str | None = None
    for index, legacy in enumerate(chronological, start=1):
        event = {
            "title": legacy.get("title") or f"Legacy event {index}",
            "goal": legacy.get("goal") or "Legacy material event",
            "result": legacy.get("result") or "Preserved during migration",
            "evidence": [legacy.get("evidence") or "none"],
            "failure_or_decision": None
            if (legacy.get("failure_or_decision") or "none").lower() == "none"
            else legacy.get("failure_or_decision"),
            "cost": legacy.get("cost") or "not measured",
            "checkpoint": legacy.get("checkpoint")
            or str(state["current"]["checkpoint"]),
        }
        transaction_id = legacy.get("transaction") or (
            "legacy:"
            + hashlib.sha256(
                f"{index}:{canonical_json(event)}".encode("utf-8")
            ).hexdigest()
        )
        timestamp = f"{legacy.get('date') or date.today().isoformat()}T00:00:00+00:00"
        record = make_record(
            sequence=index,
            previous_revision=previous_revision,
            transaction_id=transaction_id,
            kind="legacy_migration",
            event=event,
            state=None,
            timestamp=timestamp,
        )
        records.append(record)
        previous_revision = str(record["revision"])

    current = state["current"]
    assert isinstance(current, dict)
    migration_event = {
        "title": "Legacy continuity migrated",
        "goal": "Migrate canonical continuity storage",
        "result": "Preserved legacy events and committed the eventlog-v2 state",
        "evidence": [".project-continuity/EVENTS.jsonl"],
        "failure_or_decision": None,
        "cost": "not measured",
        "checkpoint": str(current["checkpoint"]),
    }
    migration_record = make_record(
        sequence=len(records) + 1,
        previous_revision=previous_revision,
        transaction_id="system:migrate-markdown-v1",
        kind="migration",
        event=migration_event,
        state=state,
    )
    records.append(migration_record)

    descriptor, raw_path = tempfile.mkstemp(
        prefix=".EVENTS.jsonl.", suffix=".tmp", dir=continuity
    )
    temporary = Path(raw_path)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            for record in records:
                handle.write(canonical_json(record).encode("utf-8") + b"\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, events_path)
    finally:
        if temporary.exists():
            temporary.unlink()
    repair_views(root, state)
    history_path = continuity / "HISTORY.md"
    if history_path.is_file() and not history_path.is_symlink():
        history_path.unlink()
    return {
        "status": "migrated",
        "from": "markdown-v1",
        "to": "eventlog-v2",
        "history_entries": len(records),
        "revision": records[-1]["revision"],
    }
