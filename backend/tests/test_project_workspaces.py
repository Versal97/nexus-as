import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

from fastapi import HTTPException
from pydantic import ValidationError

from backend.app import db as db_module
from backend.app import project_workspaces as workspaces
from backend.app import living_brain


class ProjectWorkspaceTests(unittest.TestCase):
    def setUp(self):
        handle, self.db_path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        self.db_path_patch = patch.object(db_module, "DB_PATH", self.db_path)
        self.db_path_patch.start()
        workspaces.init_workspace_db()
        living_brain.init_brain_db()

    def tearDown(self):
        self.db_path_patch.stop()
        if os.path.exists(self.db_path):
            os.unlink(self.db_path)

    def test_project_crud_and_session_isolation(self):
        project = workspaces.create_project(workspaces.ProjectCreate(
            session_id="session-a", title="VERSAL AI", goal="Build a reliable assistant"
        ))
        self.assertEqual(project["title"], "VERSAL AI")
        self.assertEqual(workspaces.list_projects("session-a")["count"], 1)
        self.assertEqual(workspaces.list_projects("session-b")["count"], 0)

        with self.assertRaises(HTTPException) as context:
            workspaces.get_project(project["id"], "session-b")
        self.assertEqual(context.exception.status_code, 404)

        updated = workspaces.update_project(
            project["id"],
            workspaces.ProjectUpdate(session_id="session-a", status="paused"),
        )
        self.assertEqual(updated["status"], "paused")

        with self.assertRaises(HTTPException) as context:
            workspaces.delete_project(project["id"], "session-b")
        self.assertEqual(context.exception.status_code, 404)

        self.assertTrue(workspaces.delete_project(project["id"], "session-a")["deleted"])
        self.assertEqual(workspaces.list_projects("session-a")["count"], 0)

    def test_project_records_and_chat_context(self):
        project = workspaces.create_project(workspaces.ProjectCreate(
            session_id="session-a", title="Mobile app", description="iPhone-first",
            goal="Ship a stable PWA",
        ))
        task = workspaces.create_record(
            project["id"],
            workspaces.RecordCreate(
                session_id="session-a", record_type="task", title="Fix mobile navigation",
                content="Check settings and message composer", status="in_progress",
            ),
        )
        decision = workspaces.create_record(
            project["id"],
            workspaces.RecordCreate(
                session_id="session-a", record_type="decision", title="Target platform",
                content="iPhone-first PWA",
            ),
        )

        detail = workspaces.get_project(project["id"], "session-a")
        self.assertEqual(len(detail["records"]), 2)
        self.assertEqual({item["id"] for item in detail["records"]}, {task["id"], decision["id"]})

        context = workspaces.build_project_context(project["id"], "session-a")
        self.assertIn("Главная цель: Ship a stable PWA", context)
        self.assertIn("Fix mobile navigation", context)
        self.assertIn("Target platform", context)

        changed = workspaces.update_record(
            project["id"], task["id"],
            workspaces.RecordUpdate(session_id="session-a", status="done"),
        )
        self.assertEqual(changed["status"], "done")
        self.assertTrue(workspaces.delete_record(project["id"], decision["id"], "session-a")["deleted"])

        with self.assertRaises(HTTPException) as context:
            workspaces.build_project_context(project["id"], "session-b")
        self.assertEqual(context.exception.status_code, 404)

    def test_project_context_is_bounded_and_archived_projects_can_be_hidden(self):
        project = workspaces.create_project(workspaces.ProjectCreate(
            session_id="session-a", title="Bounded", description="x" * 4000,
        ))
        context = workspaces.build_project_context(project["id"], "session-a", max_chars=500)
        self.assertLessEqual(len(context), 500)

        workspaces.update_project(
            project["id"],
            workspaces.ProjectUpdate(session_id="session-a", status="archived"),
        )
        self.assertEqual(workspaces.list_projects("session-a")["count"], 0)
        self.assertEqual(workspaces.list_projects("session-a", include_archived=True)["count"], 1)

    def test_public_workspace_upload_route_keeps_claim_fields_internal(self):
        import inspect

        route = next(
            item for item in workspaces.router.routes
            if item.path.endswith("/{project_id}/files") and "POST" in item.methods
        )
        self.assertEqual(route.endpoint.__name__, "write_project_file")
        self.assertEqual(set(inspect.signature(route.endpoint).parameters), {"project_id", "body"})

    def test_project_code_workspace_crud_and_session_isolation(self):
        project = workspaces.create_project(workspaces.ProjectCreate(
            session_id="session-a", title="Code workspace",
        ))
        created = workspaces.write_project_file(
            project["id"], workspaces.ProjectFileCreate(
                session_id="session-a", path="src/main.py", content="def answer():\n    return 42\n",
            ),
        )
        self.assertTrue(created["saved"])
        self.assertEqual(created["path"], "src/main.py")
        self.assertEqual(workspaces.list_project_files(project["id"], "session-a")["count"], 1)
        loaded = workspaces.read_project_file(project["id"], created["id"], "session-a")
        self.assertIn("return 42", loaded["content"])
        validation = workspaces.validate_project_python(project["id"], created["id"], "session-a")
        self.assertTrue(validation["valid"])
        self.assertFalse(validation["execution_performed"])

        with self.assertRaises(HTTPException) as context:
            workspaces.read_project_file(project["id"], created["id"], "session-b")
        self.assertEqual(context.exception.status_code, 404)
        with self.assertRaises(HTTPException) as context:
            workspaces.write_project_file(
                project["id"], workspaces.ProjectFileCreate(
                    session_id="session-a", path="../escape.py", content="pass",
                ),
            )
        self.assertEqual(context.exception.status_code, 422)

        invalid = workspaces.write_project_file(
            project["id"], workspaces.ProjectFileCreate(
                session_id="session-a", path="broken.py", content="def broken(:\n",
            ),
        )
        syntax = workspaces.validate_project_python(project["id"], invalid["id"], "session-a")
        self.assertFalse(syntax["valid"])
        self.assertEqual(syntax["check"], "python_ast_parse")
        self.assertTrue(workspaces.delete_project_file(project["id"], created["id"], "session-a")["deleted"])

    def test_agent_workspace_write_accepts_current_claim(self):
        project = workspaces.create_project(workspaces.ProjectCreate(
            session_id="session-a", title="Valid claimed write",
        ))
        task_id = living_brain.save_planned_task("session-a", "Generate a workspace file", {"steps": []})
        token = living_brain.claim_step_execution(
            task_id, "session-a", 3, now=100, lease_seconds=60,
        )
        body = workspaces.ProjectFileCreate(
            session_id="session-a", path="src/valid.py", content="answer = 42\n",
        )
        with patch("backend.app.project_workspaces.time.time", return_value=120):
            saved = workspaces._write_project_file(
                project["id"], body,
                claim_task_id=task_id, claim_step_number=3, claim_token=token,
            )
        self.assertTrue(saved["saved"])
        self.assertEqual(workspaces.list_project_files(project["id"], "session-a")["count"], 1)

    def test_agent_workspace_write_rejects_replaced_claim_token(self):
        project = workspaces.create_project(workspaces.ProjectCreate(
            session_id="session-a", title="Replaced claim",
        ))
        task_id = living_brain.save_planned_task("session-a", "Generate a workspace file", {"steps": []})
        stale_token = living_brain.claim_step_execution(
            task_id, "session-a", 4, now=100, lease_seconds=60,
        )
        current_token = living_brain.claim_step_execution(
            task_id, "session-a", 4, now=160, lease_seconds=60,
        )
        self.assertNotEqual(stale_token, current_token)
        body = workspaces.ProjectFileCreate(
            session_id="session-a", path="src/stale.py", content="answer = -1\n",
        )
        with patch("backend.app.project_workspaces.time.time", return_value=170):
            with self.assertRaises(HTTPException) as raised:
                workspaces._write_project_file(
                    project["id"], body,
                    claim_task_id=task_id, claim_step_number=4, claim_token=stale_token,
                )
        self.assertEqual(raised.exception.status_code, 409)
        self.assertEqual(workspaces.list_project_files(project["id"], "session-a")["count"], 0)

    def test_agent_workspace_write_requires_live_claim_and_rolls_back_if_lease_expires(self):
        project = workspaces.create_project(workspaces.ProjectCreate(
            session_id="session-a", title="Fenced workspace",
        ))
        task_id = living_brain.save_planned_task("session-a", "Generate a workspace file", {"steps": []})
        token = living_brain.claim_step_execution(
            task_id, "session-a", 1, now=100, lease_seconds=60,
        )
        self.assertTrue(token)
        body = workspaces.ProjectFileCreate(
            session_id="session-a", path="src/generated.py", content="answer = 42\n",
        )

        with patch("backend.app.project_workspaces.time.time", return_value=160):
            with self.assertRaises(HTTPException) as raised:
                workspaces._write_project_file(
                    project["id"], body,
                    claim_task_id=task_id, claim_step_number=1, claim_token=token,
                )
        self.assertEqual(raised.exception.status_code, 409)
        self.assertEqual(workspaces.list_project_files(project["id"], "session-a")["count"], 0)

    def test_agent_workspace_write_rolls_back_when_lease_expires_during_write(self):
        project = workspaces.create_project(workspaces.ProjectCreate(
            session_id="session-a", title="Lease expiry during write",
        ))
        task_id = living_brain.save_planned_task("session-a", "Generate a workspace file", {"steps": []})
        token = living_brain.claim_step_execution(
            task_id, "session-a", 2, now=100, lease_seconds=60,
        )
        self.assertTrue(token)
        body = workspaces.ProjectFileCreate(
            session_id="session-a", path="src/generated.py", content="answer = 42\n",
        )

        # The first check is before expiry; the second is after expiry.
        with patch("backend.app.project_workspaces.time.time", side_effect=[120, 160]):
            with self.assertRaises(HTTPException) as raised:
                workspaces._write_project_file(
                    project["id"], body,
                    claim_task_id=task_id, claim_step_number=2, claim_token=token,
                )
        self.assertEqual(raised.exception.status_code, 409)
        self.assertEqual(workspaces.list_project_files(project["id"], "session-a")["count"], 0)

    def test_concurrent_project_file_writes_cannot_exceed_session_quota(self):
        project = workspaces.create_project(workspaces.ProjectCreate(
            session_id="quota-session", title="Quota race",
        ))
        barrier = Barrier(2)

        def write(path):
            barrier.wait()
            try:
                return workspaces.write_project_file(
                    project["id"],
                    workspaces.ProjectFileCreate(
                        session_id="quota-session", path=path, content="123456",
                    ),
                )
            except HTTPException as exc:
                return exc.status_code

        with patch.object(workspaces, "MAX_SESSION_WORKSPACE_BYTES", 10):
            with ThreadPoolExecutor(max_workers=2) as executor:
                results = list(executor.map(write, ["first.txt", "second.txt"]))

        self.assertEqual(sum(isinstance(item, dict) for item in results), 1)
        self.assertEqual(results.count(413), 1)
        with db_module.connect() as db:
            totals = db.execute(
                "SELECT COALESCE(SUM(byte_size), 0), COUNT(*) "
                "FROM project_workspace_files WHERE session_id = ?",
                ("quota-session",),
            ).fetchone()
        self.assertLessEqual(totals[0], 10)
        self.assertEqual(totals[1], 1)

    def test_workspace_path_rejects_absolute_hidden_and_traversal_paths(self):
        for path in ("/etc/passwd", "../secret.txt", ".env", "src/../secret.py", "src//main.py", "src" + chr(92) + "secret.py"):
            with self.subTest(path=path):
                with self.assertRaises(HTTPException):
                    workspaces._validate_project_file_path(path)

    def test_empty_project_update_is_rejected(self):
        with self.assertRaises(ValidationError):
            workspaces.ProjectUpdate(session_id="session-a")


if __name__ == "__main__":
    unittest.main()
