import sqlite3

import pytest
from fastapi import HTTPException

from app import project_workspaces as workspaces


@pytest.fixture
def workspace_db(monkeypatch, tmp_path):
    path = tmp_path / "workspaces.sqlite3"

    def connect():
        db = sqlite3.connect(path)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        return db

    monkeypatch.setattr(workspaces, "connect", connect)
    workspaces.init_workspace_db()
    yield


def test_project_crud_and_session_isolation(workspace_db):
    project = workspaces.create_project(workspaces.ProjectCreate(
        session_id="session-a", title="VERSAL AI", goal="Build a reliable assistant"
    ))
    assert project["title"] == "VERSAL AI"
    assert workspaces.list_projects("session-a")["count"] == 1
    assert workspaces.list_projects("session-b")["count"] == 0

    with pytest.raises(HTTPException) as error:
        workspaces.get_project(project["id"], "session-b")
    assert error.value.status_code == 404

    updated = workspaces.update_project(
        project["id"],
        workspaces.ProjectUpdate(session_id="session-a", status="paused"),
    )
    assert updated["status"] == "paused"

    with pytest.raises(HTTPException) as error:
        workspaces.delete_project(project["id"], "session-b")
    assert error.value.status_code == 404

    assert workspaces.delete_project(project["id"], "session-a")["deleted"] is True
    assert workspaces.list_projects("session-a")["count"] == 0


def test_project_records_and_chat_context(workspace_db):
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
    assert len(detail["records"]) == 2
    assert {item["id"] for item in detail["records"]} == {task["id"], decision["id"]}

    context = workspaces.build_project_context(project["id"], "session-a")
    assert "Главная цель: Ship a stable PWA" in context
    assert "Fix mobile navigation" in context
    assert "Target platform" in context

    changed = workspaces.update_record(
        project["id"], task["id"],
        workspaces.RecordUpdate(session_id="session-a", status="done"),
    )
    assert changed["status"] == "done"
    assert workspaces.delete_record(project["id"], decision["id"], "session-a")["deleted"] is True

    with pytest.raises(HTTPException) as error:
        workspaces.build_project_context(project["id"], "session-b")
    assert error.value.status_code == 404


def test_project_context_is_bounded_and_archived_projects_can_be_hidden(workspace_db):
    project = workspaces.create_project(workspaces.ProjectCreate(
        session_id="session-a", title="Bounded", description="x" * 4000,
    ))
    context = workspaces.build_project_context(project["id"], "session-a", max_chars=500)
    assert len(context) <= 500

    workspaces.update_project(
        project["id"],
        workspaces.ProjectUpdate(session_id="session-a", status="archived"),
    )
    assert workspaces.list_projects("session-a")["count"] == 0
    assert workspaces.list_projects("session-a", include_archived=True)["count"] == 1


def test_empty_project_update_is_rejected():
    with pytest.raises(ValueError):
        workspaces.ProjectUpdate(session_id="session-a")
