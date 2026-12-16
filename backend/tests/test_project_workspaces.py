import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from pydantic import ValidationError

from backend.app import db as db_module
from backend.app import project_workspaces as workspaces


class ProjectWorkspaceTests(unittest.TestCase):
    def setUp(self):
        handle, self.db_path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        self.db_path_patch = patch.object(db_module, "DB_PATH", self.db_path)
        self.db_path_patch.start()
        workspaces.init_workspace_db()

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

    def test_empty_project_update_is_rejected(self):
        with self.assertRaises(ValidationError):
            workspaces.ProjectUpdate(session_id="session-a")


if __name__ == "__main__":
    unittest.main()
