from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "continuity.py"
INIT_WRAPPER = REPO_ROOT / "scripts" / "init_project_continuity.py"
CHECK_WRAPPER = REPO_ROOT / "scripts" / "check_project_continuity.py"


class ContinuityCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        result = self.run_cli("init")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"], "created")

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def run_program(
        self,
        program: Path,
        *arguments: str,
        transaction: dict[str, object] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        environment = dict(os.environ)
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        return subprocess.run(
            [sys.executable, "-B", str(program), *arguments, "--root", str(self.root)],
            input=json.dumps(transaction, ensure_ascii=False)
            if transaction is not None
            else None,
            text=True,
            encoding="utf-8",
            capture_output=True,
            env=environment,
            check=False,
        )

    def run_cli(
        self, command: str, transaction: dict[str, object] | None = None
    ) -> subprocess.CompletedProcess[str]:
        return self.run_program(SCRIPT, command, transaction=transaction)

    def sync(self) -> dict[str, object]:
        result = self.run_cli("sync")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def transaction(self, revision: str) -> dict[str, object]:
        return {
            "base_revision": revision,
            "goal": "Confirm the project baseline",
            "result": "The baseline is verified",
            "checkpoint": "baseline verified",
            "outcome": "The baseline is verified and the first deliverable is active.",
            "milestone": "M1",
            "evidence": ["evidence/baseline.txt"],
            "cost": {"elapsed_seconds": 3},
            "facts_add": ["The baseline evidence is durable."],
            "facts_remove": [
                "No project-specific completion claim has been recorded yet."
            ],
            "blocker": None,
            "decision": None,
            "completion_locks": [
                {
                    "item": "Project baseline",
                    "status": "completed_locked",
                    "evidence": "evidence/baseline.txt",
                }
            ],
            "milestone_updates": [
                {
                    "id": "M0",
                    "status": "completed_locked",
                    "evidence": ["evidence/baseline.txt"],
                },
                {"id": "M1", "status": "in_progress"},
            ],
        }

    def test_init_check_and_sync(self) -> None:
        check = self.run_cli("check")
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
        self.assertEqual(json.loads(check.stdout)["status"], "pass")

        state = self.sync()
        self.assertEqual(state["status"], "ok")
        self.assertEqual(state["format"], "markdown-v1")
        self.assertEqual(state["milestone"]["id"], "M0")
        self.assertTrue(str(state["revision"]).startswith("sha256:"))

    def test_checkpoint_updates_all_relevant_records(self) -> None:
        state = self.sync()
        transaction = self.transaction(str(state["revision"]))
        result = self.run_cli("checkpoint", transaction)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["status"], "applied")
        self.assertEqual(
            set(payload["changed"]), {"CURRENT.md", "ROADMAP.md", "HISTORY.md"}
        )

        current = (self.root / ".project-continuity" / "CURRENT.md").read_text(
            encoding="utf-8"
        )
        history = (self.root / ".project-continuity" / "HISTORY.md").read_text(
            encoding="utf-8"
        )
        roadmap = (self.root / ".project-continuity" / "ROADMAP.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("Current milestone: M1", current)
        self.assertIn("Project baseline | completed_locked", current)
        self.assertIn("- Transaction: sha256:", history)
        self.assertLess(
            history.index("baseline verified"),
            history.index("Continuity system initialized"),
        )
        self.assertIn("Status: completed_locked", roadmap)

        updated = self.sync()
        self.assertEqual(updated["milestone"]["id"], "M1")
        self.assertEqual(updated["milestone"]["status"], "in_progress")
        self.assertEqual(updated["blocker"], None)

    def test_checkpoint_rejects_stale_revision(self) -> None:
        transaction = self.transaction("sha256:stale")
        result = self.run_cli("checkpoint", transaction)
        self.assertEqual(result.returncode, 2)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["status"], "fail")
        self.assertIn("revision conflict", payload["error"])

    def test_checkpoint_retry_is_idempotent(self) -> None:
        transaction = self.transaction(str(self.sync()["revision"]))
        first = self.run_cli("checkpoint", transaction)
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        second = self.run_cli("checkpoint", transaction)
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        self.assertEqual(json.loads(second.stdout)["status"], "already_applied")
        history = (self.root / ".project-continuity" / "HISTORY.md").read_text(
            encoding="utf-8"
        )
        self.assertEqual(history.count("- Transaction:"), 1)

    def test_verified_route_can_be_upserted_transactionally(self) -> None:
        transaction = self.transaction(str(self.sync()["revision"]))
        transaction["verified_route"] = "R1"
        transaction["route_updates"] = [
            {
                "id": "R1",
                "title": "Verify the baseline",
                "status": "verified",
                "applies_to": "canonical Markdown continuity projects",
                "prerequisites": ["The continuity files exist."],
                "canonical_sequence": ["Run sync.", "Check the evidence."],
                "expected_outputs": ["A valid compact snapshot."],
                "verification": ["Run continuity.py check."],
                "stop_conditions": ["Stop when validation fails."],
                "invalidation_conditions": ["The continuity schema changes."],
                "last_successful_evidence": ["evidence/baseline.txt"],
            }
        ]
        result = self.run_cli("checkpoint", transaction)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        state = self.sync()
        self.assertEqual(state["verified_route"]["id"], "R1")
        self.assertEqual(state["verified_route"]["status"], "verified")

    def test_report_is_rendered_without_persisting_a_fifth_record(self) -> None:
        result = self.run_cli("report")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("current progress", result.stdout)
        self.assertIn("**Completed and locked**", result.stdout)
        self.assertIn("**Continuity records**", result.stdout)
        names = {item.name for item in (self.root / ".project-continuity").iterdir()}
        self.assertEqual(names, {"CURRENT.md", "ROADMAP.md", "HISTORY.md", "ROUTES.md"})

    def test_backward_compatible_wrappers(self) -> None:
        check = self.run_program(CHECK_WRAPPER)
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
        self.assertEqual(json.loads(check.stdout)["status"], "pass")

        other = Path(self.temporary.name) / "other"
        other.mkdir()
        environment = dict(os.environ)
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        init = subprocess.run(
            [
                sys.executable,
                "-B",
                str(INIT_WRAPPER),
                "--root",
                str(other),
            ],
            text=True,
            encoding="utf-8",
            capture_output=True,
            env=environment,
            check=False,
        )
        self.assertEqual(init.returncode, 0, init.stdout + init.stderr)
        self.assertEqual(json.loads(init.stdout)["status"], "created")

    def test_secret_is_rejected_before_write(self) -> None:
        transaction = self.transaction(str(self.sync()["revision"]))
        transaction["evidence"] = ["api_key=abcdefghijklmnopqrstuvwxyz123456"]
        result = self.run_cli("checkpoint", transaction)
        self.assertEqual(result.returncode, 2)
        self.assertIn("possible secret", json.loads(result.stdout)["error"])

    def test_material_checkpoint_removes_deprecated_next_action_fields(self) -> None:
        continuity = self.root / ".project-continuity"
        current_path = continuity / "CURRENT.md"
        history_path = continuity / "HISTORY.md"
        current_path.write_text(
            current_path.read_text(encoding="utf-8")
            + "\n## Next\n\nRepeat the previous run.\n",
            encoding="utf-8",
        )
        history_path.write_text(
            history_path.read_text(encoding="utf-8").replace(
                "- Checkpoint: continuity system initialized",
                "- Checkpoint: continuity system initialized\n- Next: Repeat the previous run",
            ),
            encoding="utf-8",
        )

        sync = self.sync()
        self.assertTrue(any("cleanup required" in item for item in sync["warnings"]))
        transaction = self.transaction(str(sync["revision"]))
        result = self.run_cli("checkpoint", transaction)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("## Next", current_path.read_text(encoding="utf-8"))
        self.assertNotIn("- Next:", history_path.read_text(encoding="utf-8"))
        self.assertEqual(json.loads(self.run_cli("check").stdout)["status"], "pass")


class InitializerSafetyTests(unittest.TestCase):
    def test_existing_authority_is_not_duplicated(self) -> None:
        with tempfile.TemporaryDirectory() as raw_root:
            root = Path(raw_root)
            (root / "PROJECT_STATUS.md").write_text("existing", encoding="utf-8")
            environment = dict(os.environ)
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [sys.executable, "-B", str(SCRIPT), "init", "--root", str(root)],
                text=True,
                encoding="utf-8",
                capture_output=True,
                env=environment,
                check=False,
            )
            self.assertEqual(result.returncode, 2)
            self.assertEqual(
                json.loads(result.stdout)["status"], "existing_system_detected"
            )
            self.assertFalse((root / ".project-continuity").exists())


if __name__ == "__main__":
    unittest.main()
