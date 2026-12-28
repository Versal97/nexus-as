"""HTTP regression tests for account-scoped session ownership checks."""
from fastapi import Body, Depends, FastAPI, Query
from fastapi.testclient import TestClient
from pydantic import BaseModel

from backend.app import session_authorization


class SessionBody(BaseModel):
    session_id: str


def _client(monkeypatch):
    async def fake_user_auth(_credentials):
        return {"user_id": "user-a", "email": "a@example.com"}

    monkeypatch.setattr(session_authorization, "user_auth", fake_user_auth)
    monkeypatch.setattr(
        session_authorization,
        "verify_signed_session_id",
        lambda session_id, user_id: user_id == "user-a" and session_id == "session-a",
    )

    app = FastAPI()

    @app.post("/query-and-body")
    def query_and_body(
        body: SessionBody = Body(...),
        session_id: str = Query(...),
        principal: dict = Depends(session_authorization.account_session_auth),
    ):
        return {"user_id": principal.get("user_id"), "principal_type": principal["type"], "session_id": body.session_id}

    @app.post("/body-only")
    def body_only(
        body: SessionBody,
        principal: dict = Depends(session_authorization.account_session_auth),
    ):
        return {"user_id": principal["user_id"], "session_id": body.session_id}

    @app.get("/path/{session_id}")
    def path_session(
        session_id: str,
        principal: dict = Depends(session_authorization.account_session_auth),
    ):
        return {"user_id": principal.get("user_id"), "principal_type": principal["type"], "session_id": session_id}

    return TestClient(app)


def test_query_and_body_must_both_belong_to_authenticated_account(monkeypatch):
    client = _client(monkeypatch)
    headers = {"Authorization": "Bearer test-user-token"}

    own = client.post(
        "/query-and-body",
        params={"session_id": "session-a"},
        json={"session_id": "session-a"},
        headers=headers,
    )
    assert own.status_code == 200, own.text

    body_from_other_account = client.post(
        "/query-and-body",
        params={"session_id": "session-a"},
        json={"session_id": "session-b"},
        headers=headers,
    )
    assert body_from_other_account.status_code == 403

    query_from_other_account = client.post(
        "/query-and-body",
        params={"session_id": "session-b"},
        json={"session_id": "session-a"},
        headers=headers,
    )
    assert query_from_other_account.status_code == 403

    duplicate_query = client.post(
        "/query-and-body",
        params=[("session_id", "session-a"), ("session_id", "session-b")],
        json={"session_id": "session-a"},
        headers=headers,
    )
    assert duplicate_query.status_code == 403


def test_body_and_path_session_ids_are_account_scoped(monkeypatch):
    client = _client(monkeypatch)
    headers = {"Authorization": "Bearer test-user-token"}

    own_body = client.post(
        "/body-only", json={"session_id": "session-a"}, headers=headers
    )
    assert own_body.status_code == 200, own_body.text

    foreign_body = client.post(
        "/body-only", json={"session_id": "session-b"}, headers=headers
    )
    assert foreign_body.status_code == 403

    own_path = client.get("/path/session-a", headers=headers)
    assert own_path.status_code == 200, own_path.text

    foreign_path = client.get("/path/session-b", headers=headers)
    assert foreign_path.status_code == 403


def test_service_principal_keeps_explicit_session_independent_access(monkeypatch):
    monkeypatch.setattr(session_authorization, "API_TOKEN", "service-token")
    client = _client(monkeypatch)
    response = client.get(
        "/path/any-session",
        headers={"Authorization": "Bearer service-token"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["principal_type"] == "service"
    assert response.json()["user_id"] is None
