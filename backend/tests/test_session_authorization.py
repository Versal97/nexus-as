"""HTTP regression tests for account-scoped session ownership checks."""
import unittest
from unittest.mock import patch

from fastapi import Body, Depends, FastAPI, Query
from fastapi.testclient import TestClient
from pydantic import BaseModel

from backend.app import session_authorization


class SessionBody(BaseModel):
    session_id: str


class SessionAuthorizationHTTPTests(unittest.TestCase):
    def setUp(self):
        async def fake_user_auth(_credentials):
            return {"user_id": "user-a", "email": "a@example.com"}

        self.user_auth_patch = patch.object(
            session_authorization, "user_auth", fake_user_auth
        )
        self.verify_patch = patch.object(
            session_authorization,
            "verify_signed_session_id",
            lambda session_id, user_id: (
                user_id == "user-a" and session_id == "session-a"
            ),
        )
        self.api_token_patch = patch.object(
            session_authorization, "API_TOKEN", ""
        )
        self.user_auth_patch.start()
        self.verify_patch.start()
        self.api_token_patch.start()
        self.addCleanup(self.user_auth_patch.stop)
        self.addCleanup(self.verify_patch.stop)
        self.addCleanup(self.api_token_patch.stop)

        app = FastAPI()

        @app.post("/query-and-body")
        def query_and_body(
            body: SessionBody = Body(...),
            session_id: str = Query(...),
            principal: dict = Depends(session_authorization.account_session_auth),
        ):
            return {
                "user_id": principal.get("user_id"),
                "principal_type": principal["type"],
                "session_id": body.session_id,
            }

        @app.post("/body-only")
        def body_only(
            body: SessionBody,
            principal: dict = Depends(session_authorization.account_session_auth),
        ):
            return {
                "user_id": principal.get("user_id"),
                "principal_type": principal["type"],
                "session_id": body.session_id,
            }

        @app.get("/path/{session_id}")
        def path_session(
            session_id: str,
            principal: dict = Depends(session_authorization.account_session_auth),
        ):
            return {
                "user_id": principal.get("user_id"),
                "principal_type": principal["type"],
                "session_id": session_id,
            }

        @app.get("/v1/learning/run-due")
        def service_only_route(
            principal: dict = Depends(session_authorization.account_session_auth),
        ):
            return {"principal_type": principal["type"]}

        self.client = TestClient(app)
        self.headers = {"Authorization": "Bearer test-user-token"}

    def test_query_and_body_must_both_belong_to_authenticated_account(self):
        own = self.client.post(
            "/query-and-body",
            params={"session_id": "session-a"},
            json={"session_id": "session-a"},
            headers=self.headers,
        )
        self.assertEqual(own.status_code, 200, own.text)
        self.assertEqual(own.json()["principal_type"], "user")

        body_from_other_account = self.client.post(
            "/query-and-body",
            params={"session_id": "session-a"},
            json={"session_id": "session-b"},
            headers=self.headers,
        )
        self.assertEqual(body_from_other_account.status_code, 403)

        query_from_other_account = self.client.post(
            "/query-and-body",
            params={"session_id": "session-b"},
            json={"session_id": "session-a"},
            headers=self.headers,
        )
        self.assertEqual(query_from_other_account.status_code, 403)

        duplicate_query = self.client.post(
            "/query-and-body",
            params=[("session_id", "session-a"), ("session_id", "session-b")],
            json={"session_id": "session-a"},
            headers=self.headers,
        )
        self.assertEqual(duplicate_query.status_code, 403)

    def test_body_and_path_session_ids_are_account_scoped(self):
        own_body = self.client.post(
            "/body-only", json={"session_id": "session-a"}, headers=self.headers
        )
        self.assertEqual(own_body.status_code, 200, own_body.text)

        foreign_body = self.client.post(
            "/body-only", json={"session_id": "session-b"}, headers=self.headers
        )
        self.assertEqual(foreign_body.status_code, 403)

        own_path = self.client.get("/path/session-a", headers=self.headers)
        self.assertEqual(own_path.status_code, 200, own_path.text)

        foreign_path = self.client.get("/path/session-b", headers=self.headers)
        self.assertEqual(foreign_path.status_code, 403)

    def test_service_principal_keeps_explicit_access_and_users_cannot_call_service_routes(self):
        user_response = self.client.get(
            "/v1/learning/run-due", headers=self.headers
        )
        self.assertEqual(user_response.status_code, 403)

        with patch.object(session_authorization, "API_TOKEN", "service-token"):
            response = self.client.get(
                "/path/any-session",
                headers={"Authorization": "Bearer service-token"},
            )
            service_only_response = self.client.get(
                "/v1/learning/run-due",
                headers={"Authorization": "Bearer service-token"},
            )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["principal_type"], "service")
        self.assertIsNone(response.json()["user_id"])
        self.assertEqual(service_only_response.status_code, 200, service_only_response.text)
        self.assertEqual(service_only_response.json()["principal_type"], "service")


    def test_remaining_session_routes_use_account_session_guard(self):
        from backend.app import (
            companion_cycle,
            consciousness_core,
            proactive_dialogue,
            research_cycle,
        )

        checks = (
            (research_cycle.router, "run_research_cycle"),
            (proactive_dialogue.router, "suggest_next_steps"),
            (companion_cycle.router, "run_companion_cycle"),
            (consciousness_core.router, "add_experience"),
            (
                consciousness_core.router,
                "link_forecast_to_causal_hypothesis",
            ),
        )
        for router, endpoint_name in checks:
            with self.subTest(endpoint=endpoint_name):
                route = next(
                    route
                    for route in router.routes
                    if getattr(route.endpoint, "__name__", None) == endpoint_name
                )
                dependencies = {
                    dependency.call for dependency in route.dependant.dependencies
                }
                self.assertIn(
                    session_authorization.account_session_auth,
                    dependencies,
                )


if __name__ == "__main__":
    unittest.main()
