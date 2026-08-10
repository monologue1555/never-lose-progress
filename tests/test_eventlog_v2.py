from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "continuity.py"


def load_engine():
    spec = importlib.util.spec_from_file_location("continuity_engine", SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load continuity engine")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class V2CliTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        created = self.run_cli("init")
        self.assertEqual(created.returncode, 0, created.stdout + created.stderr)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def run_cli(
        self,
        command: str,
        *arguments: str,
        transaction: dict[str, object] | None = None,
        environment: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        process_environment = dict(os.environ)
        process_environment["PYTHONDONTWRITEBYTECODE"] = "1"
        process_environment["PYTHONUTF8"] = "1"
        if environment:
            process_environment.update(environment)
        return subprocess.run(
            [
                sys.executable,
                "-B",
                str(SCRIPT),
                command,
                *arguments,
                "--root",
                str(self.root),
            ],
            input=json.dumps(transaction, ensure_ascii=False)
            if transaction is not None
            else None,
            text=True,
            encoding="utf-8",
            capture_output=True,
            env=process_environment,
            check=False,
        )

    def sync(self) -> dict[str, object]:
        result = self.run_cli("sync")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def transaction(self, revision: str, suffix: str = "one") -> dict[str, object]:
        return {
            "base_revision": revision,
            "transaction_id": f"v2-test:{suffix}",
            "goal": "Exercise the event-log checkpoint",
            "result": f"Checkpoint {suffix} completed",
            "checkpoint": f"event-log checkpoint {suffix}",
            "evidence": [f"evidence/{suffix}.json"],
        }

    def cross_view_transaction(self, revision: str, suffix: str) -> dict[str, object]:
        transaction = self.transaction(revision, suffix)
        route_id = f"R-{suffix}"
        transaction["milestone_updates"] = [
            {
                "id": "M0",
                "status": "completed_locked",
                "evidence": [f"evidence/{suffix}.json"],
            }
        ]
        transaction["verified_route"] = route_id
        transaction["route_updates"] = [
            {
                "id": route_id,
                "title": "Crash recovery route",
                "status": "verified",
                "applies_to": "event-log recovery tests",
                "prerequisites": ["initialized continuity state"],
                "canonical_sequence": ["append event", "repair views"],
                "expected_outputs": ["three consistent derived views"],
                "verification": ["sync reports repaired views"],
                "stop_conditions": ["event append fails"],
                "invalidation_conditions": ["revision chain is invalid"],
                "last_successful_evidence": [f"evidence/{suffix}.json"],
            }
        ]
        return transaction


class EventLogTests(V2CliTestCase):
    def test_init_creates_event_log_and_derived_views(self) -> None:
        continuity = self.root / ".project-continuity"
        names = {path.name for path in continuity.iterdir()}
        self.assertEqual(
            names, {"CURRENT.md", "ROADMAP.md", "ROUTES.md", "EVENTS.jsonl"}
        )
        state = self.sync()
        self.assertEqual(state["format"], "eventlog-v2")
        self.assertEqual(state["record_health"]["history_entries"], 1)

    def test_sync_repairs_views_after_committed_event_crash(self) -> None:
        before = self.sync()
        transaction = self.cross_view_transaction(str(before["revision"]), "crash")
        failed = self.run_cli(
            "checkpoint",
            transaction=transaction,
            environment={"NLP_TEST_FAILPOINT": "after_event_append"},
        )
        self.assertEqual(failed.returncode, 2, failed.stdout + failed.stderr)
        self.assertIn("injected failure", json.loads(failed.stdout)["error"])

        recovered = self.sync()
        self.assertEqual(recovered["checkpoint"], "event-log checkpoint crash")
        self.assertEqual(
            set(recovered["recovered_views"]),
            {"CURRENT.md", "ROADMAP.md", "ROUTES.md"},
        )
        retry = self.run_cli("checkpoint", transaction=transaction)
        self.assertEqual(retry.returncode, 0, retry.stdout + retry.stderr)
        self.assertEqual(json.loads(retry.stdout)["status"], "already_applied")

    def test_sync_repairs_a_crash_between_view_replacements(self) -> None:
        before = self.sync()
        transaction = self.cross_view_transaction(
            str(before["revision"]), "between-views"
        )
        failed = self.run_cli(
            "checkpoint",
            transaction=transaction,
            environment={"NLP_TEST_FAILPOINT": "after_first_view"},
        )
        self.assertEqual(failed.returncode, 2, failed.stdout + failed.stderr)
        self.assertIn("first view replacement", json.loads(failed.stdout)["error"])

        recovered = self.sync()
        self.assertEqual(set(recovered["recovered_views"]), {"ROADMAP.md", "ROUTES.md"})
        self.assertEqual(recovered["checkpoint"], "event-log checkpoint between-views")

    def test_history_reads_recent_events_from_jsonl(self) -> None:
        revision = str(self.sync()["revision"])
        for suffix in ("one", "two", "three"):
            result = self.run_cli(
                "checkpoint", transaction=self.transaction(revision, suffix)
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            revision = str(json.loads(result.stdout)["revision"])

        history = self.run_cli("history", "--limit", "2")
        self.assertEqual(history.returncode, 0, history.stdout + history.stderr)
        payload = json.loads(history.stdout)
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["total"], 4)
        self.assertEqual(
            [event["checkpoint"] for event in payload["events"]],
            ["event-log checkpoint three", "event-log checkpoint two"],
        )

    def test_sync_truncates_an_incomplete_event_tail(self) -> None:
        events_path = self.root / ".project-continuity" / "EVENTS.jsonl"
        committed_size = events_path.stat().st_size
        with events_path.open("ab") as handle:
            handle.write(b'{"incomplete":')

        inspected = self.run_cli("sync", "--read-only")
        self.assertEqual(inspected.returncode, 0, inspected.stdout + inspected.stderr)
        inspection = json.loads(inspected.stdout)
        self.assertTrue(inspection["read_only"])
        self.assertTrue(inspection["recovery_required"])
        self.assertGreater(events_path.stat().st_size, committed_size)

        recovered = self.sync()
        self.assertTrue(recovered["recovered_log_tail"])
        self.assertEqual(events_path.stat().st_size, committed_size)
        self.assertEqual(recovered["checkpoint"], "continuity system initialized")

    def test_sync_discards_an_invalid_complete_tail(self) -> None:
        events_path = self.root / ".project-continuity" / "EVENTS.jsonl"
        committed_size = events_path.stat().st_size
        with events_path.open("ab") as handle:
            handle.write(b"{}\n")

        recovered = self.sync()
        self.assertTrue(recovered["recovered_log_tail"])
        self.assertEqual(events_path.stat().st_size, committed_size)

    def test_sync_rebuilds_a_missing_derived_view(self) -> None:
        current_path = self.root / ".project-continuity" / "CURRENT.md"
        current_path.unlink()

        recovered = self.sync()
        self.assertEqual(recovered["recovered_views"], ["CURRENT.md"])
        self.assertTrue(current_path.is_file())

    def test_read_only_sync_reports_but_does_not_repair_a_stale_view(self) -> None:
        current_path = self.root / ".project-continuity" / "CURRENT.md"
        current_path.write_text("tampered\n", encoding="utf-8")

        inspected = self.run_cli("sync", "--read-only")
        self.assertEqual(inspected.returncode, 0, inspected.stdout + inspected.stderr)
        payload = json.loads(inspected.stdout)
        self.assertTrue(payload["read_only"])
        self.assertTrue(payload["recovery_required"])
        self.assertIn("CURRENT.md", " ".join(payload["recovery_issues"]))
        self.assertEqual(current_path.read_text(encoding="utf-8"), "tampered\n")

        repaired = self.sync()
        self.assertEqual(repaired["recovered_views"], ["CURRENT.md"])

    def test_deep_check_detects_corrupt_older_event(self) -> None:
        revision = str(self.sync()["revision"])
        result = self.run_cli(
            "checkpoint", transaction=self.transaction(revision, "second")
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        events_path = self.root / ".project-continuity" / "EVENTS.jsonl"
        lines = events_path.read_text(encoding="utf-8").splitlines()
        first = json.loads(lines[0])
        first["event"]["result"] = "tampered"
        lines[0] = json.dumps(
            first, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
        events_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

        fast = self.run_cli("check")
        self.assertEqual(fast.returncode, 0, fast.stdout + fast.stderr)
        deep = self.run_cli("check", "--deep")
        self.assertEqual(deep.returncode, 2, deep.stdout + deep.stderr)
        self.assertIn("checksum", " ".join(json.loads(deep.stdout)["failures"]))


class RoadmapStructureTests(V2CliTestCase):
    def test_checkpoint_can_change_complete_roadmap_structure(self) -> None:
        state = self.sync()
        transaction = self.transaction(str(state["revision"]), "roadmap")
        transaction.update(
            {
                "milestone": "M2",
                "roadmap": {
                    "north_star": "Deliver a fully verified continuity engine.",
                    "critical_path": ["M0", "M1", "M2"],
                    "milestone_upserts": [
                        {
                            "id": "M1",
                            "status": "completed_locked",
                            "evidence": ["evidence/m1.json"],
                        },
                        {
                            "id": "M2",
                            "title": "Recover atomically",
                            "status": "in_progress",
                            "dependencies": ["M1"],
                            "definition_of_done": [
                                "A committed event rebuilds every derived view."
                            ],
                            "evidence": ["pending"],
                        },
                    ],
                    "milestone_remove": [],
                    "decision_gate_upserts": [
                        {
                            "id": "D2",
                            "needed_before": "M2",
                            "owner": "project owner",
                            "status": "pending",
                        }
                    ],
                    "decision_gate_remove": ["D1"],
                },
            }
        )
        result = self.run_cli("checkpoint", transaction=transaction)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

        updated = self.sync()
        self.assertEqual(updated["milestone"]["id"], "M2")
        self.assertEqual(updated["milestone"]["dependencies"], ["M1"])
        roadmap = updated["roadmap"]
        self.assertEqual(roadmap["critical_path"], ["M0", "M1", "M2"])
        self.assertEqual([gate["id"] for gate in roadmap["decision_gates"]], ["D2"])
        roadmap_text = (self.root / ".project-continuity" / "ROADMAP.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("## M2 — Recover atomically", roadmap_text)
        self.assertIn("M0 → M1 → M2", roadmap_text)

    def test_invalid_structural_roadmap_change_is_rejected(self) -> None:
        state = self.sync()
        transaction = self.transaction(str(state["revision"]), "invalid-roadmap")
        transaction["roadmap"] = {
            "critical_path": ["M0", "MISSING"],
            "milestone_upserts": [],
            "milestone_remove": [],
            "decision_gate_upserts": [],
            "decision_gate_remove": [],
        }
        result = self.run_cli("checkpoint", transaction=transaction)
        self.assertEqual(result.returncode, 2)
        self.assertIn("unknown milestone", json.loads(result.stdout)["error"])

    def test_same_milestone_cannot_be_upserted_and_removed(self) -> None:
        state = self.sync()
        transaction = self.transaction(str(state["revision"]), "roadmap-conflict")
        transaction["roadmap"] = {
            "milestone_upserts": [{"id": "M1", "status": "in_progress"}],
            "milestone_remove": ["M1"],
        }
        result = self.run_cli("checkpoint", transaction=transaction)
        self.assertEqual(result.returncode, 2)
        self.assertIn("upsert and remove", json.loads(result.stdout)["error"])
        self.assertEqual(self.sync()["revision"], state["revision"])

    def test_simple_and_structural_milestone_updates_cannot_overlap(self) -> None:
        state = self.sync()
        transaction = self.transaction(str(state["revision"]), "roadmap-overlap")
        transaction["milestone_updates"] = [{"id": "M1", "status": "in_progress"}]
        transaction["roadmap"] = {
            "milestone_upserts": [{"id": "M1", "evidence": ["evidence/m1.json"]}]
        }
        result = self.run_cli("checkpoint", transaction=transaction)
        self.assertEqual(result.returncode, 2)
        self.assertIn(
            "structural operations overlap", json.loads(result.stdout)["error"]
        )


class MigrationTests(unittest.TestCase):
    def test_legacy_markdown_migrates_explicitly(self) -> None:
        engine = load_engine()
        with tempfile.TemporaryDirectory() as raw_root:
            root = Path(raw_root)
            continuity = root / ".project-continuity"
            continuity.mkdir()
            for name, content in engine.templates(date.today().isoformat()).items():
                (continuity / name).write_text(content, encoding="utf-8", newline="\n")

            environment = dict(os.environ)
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            legacy_sync = subprocess.run(
                [sys.executable, "-B", str(SCRIPT), "sync", "--root", str(root)],
                text=True,
                encoding="utf-8",
                capture_output=True,
                env=environment,
                check=False,
            )
            self.assertEqual(
                legacy_sync.returncode, 0, legacy_sync.stdout + legacy_sync.stderr
            )
            legacy_transaction = {
                "base_revision": json.loads(legacy_sync.stdout)["revision"],
                "goal": "Attempt a legacy write",
                "result": "No write should occur",
                "checkpoint": "legacy write refused",
            }
            refused = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(SCRIPT),
                    "checkpoint",
                    "--root",
                    str(root),
                ],
                input=json.dumps(legacy_transaction),
                text=True,
                encoding="utf-8",
                capture_output=True,
                env=environment,
                check=False,
            )
            self.assertEqual(refused.returncode, 2)
            self.assertIn("migrate --apply", json.loads(refused.stdout)["error"])

            dry_run = subprocess.run(
                [sys.executable, "-B", str(SCRIPT), "migrate", "--root", str(root)],
                text=True,
                encoding="utf-8",
                capture_output=True,
                env=environment,
                check=False,
            )
            self.assertEqual(dry_run.returncode, 0, dry_run.stdout + dry_run.stderr)
            self.assertEqual(json.loads(dry_run.stdout)["status"], "dry_run")
            self.assertTrue((continuity / "HISTORY.md").exists())

            applied = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(SCRIPT),
                    "migrate",
                    "--apply",
                    "--root",
                    str(root),
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
                env=environment,
                check=False,
            )
            self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
            self.assertEqual(json.loads(applied.stdout)["status"], "migrated")
            self.assertFalse((continuity / "HISTORY.md").exists())
            self.assertTrue((continuity / "EVENTS.jsonl").exists())

            synced = subprocess.run(
                [sys.executable, "-B", str(SCRIPT), "sync", "--root", str(root)],
                text=True,
                encoding="utf-8",
                capture_output=True,
                env=environment,
                check=False,
            )
            self.assertEqual(synced.returncode, 0, synced.stdout + synced.stderr)
            payload = json.loads(synced.stdout)
            self.assertEqual(payload["format"], "eventlog-v2")
            self.assertGreaterEqual(payload["record_health"]["history_entries"], 2)

            (continuity / "HISTORY.md").write_text(
                "# stale legacy history\n", encoding="utf-8"
            )
            resumed = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(SCRIPT),
                    "migrate",
                    "--apply",
                    "--root",
                    str(root),
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
                env=environment,
                check=False,
            )
            self.assertEqual(resumed.returncode, 0, resumed.stdout + resumed.stderr)
            self.assertEqual(
                json.loads(resumed.stdout)["status"], "migration_recovered"
            )
            self.assertFalse((continuity / "HISTORY.md").exists())
