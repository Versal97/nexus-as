import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from pydantic import ValidationError

from backend.app import ai6_ci_attestation
from backend.app.ai6_activation import validated_adapter_ids
from backend.app.cognitive_core import (
    AI6CIAttestationIn,
    publish_ai6_ci_attestation,
    router as cognitive_core_router,
)
from backend.app.security import auth
from backend.app.versal_ai6 import ai6_status


def valid_payload(adapter_ids):
    return {
        "candidate_sha": "a" * 40,
        "baseline_sha": "b" * 40,
        "workflow_run_id": 12345,
        "workflow_run_url": "https://github.com/Versal97/nexus-as/actions/runs/12345",
        "artifact_sha256": "c" * 64,
        "baseline_exit_code": 0,
        "candidate_exit_code": 0,
        "candidate_full_suite_exit_code": 0,
        "candidate_javascript_exit_code": 0,
        "change_boundary_outcome": "success",
        "validated_adapter_ids": list(adapter_ids),
        "baseline_checkout_suite_executed": True,
        "candidate_full_suite_executed": True,
        "candidate_full_suite_includes_new_tests": True,
        "runner": "ephemeral_github_hosted_runner",
        "network_isolated_test_container": True,
        "production_secrets_provided": False,
        "automatic_merge": False,
        "automatic_deployment": False,
    }


class AI6CIAttestationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "ai6-attestation.sqlite3")

        def connect():
            db = sqlite3.connect(self.db_path)
            db.row_factory = sqlite3.Row
            return db

        self.connect_patcher = patch.object(ai6_ci_attestation, "connect", side_effect=connect)
        self.connect_patcher.start()

    def tearDown(self):
        self.connect_patcher.stop()
        self.temp_dir.cleanup()

    def test_service_attestation_is_stored_and_exposed_only_for_matching_runtime_commit(self):
        adapter_ids = ai6_status()["canonical_adapter_coverage"]["adapter_ids"]
        payload = valid_payload(adapter_ids)
        result = ai6_ci_attestation.store_ai6_ci_attestation(
            {"type": "service"}, payload, adapter_ids
        )
        self.assertTrue(result["stored"])
        self.assertFalse(result["runtime_commit_match"])

        with patch.dict(os.environ, {"RENDER_GIT_COMMIT": "a" * 40}, clear=False):
            attestation = ai6_ci_attestation.current_ai6_ci_attestation()
            status = ai6_status()
        self.assertEqual(attestation["commit_sha"], "a" * 40)
        self.assertEqual(attestation["workflow_run_id"], 12345)
        self.assertEqual(sorted(attestation["validated_adapter_ids"]), sorted(adapter_ids))
        stage = status["canonical_rollout"]["stages"][2]
        self.assertEqual(stage["status"], "completed")
        self.assertEqual(stage["ci_commit_sha"], "a" * 40)
        self.assertEqual(stage["validated_adapter_ids"], adapter_ids)
        self.assertEqual(stage["runtime_validation_evidence"], "not_observed")

        with patch.dict(os.environ, {"RENDER_GIT_COMMIT": "d" * 40}, clear=False):
            self.assertIsNone(ai6_ci_attestation.current_ai6_ci_attestation())

    def test_non_service_principal_cannot_publish_attestation(self):
        adapter_ids = [f"adapter-{index}" for index in range(12)]
        with self.assertRaises(HTTPException) as raised:
            ai6_ci_attestation.store_ai6_ci_attestation(
                {"type": "user"}, valid_payload(adapter_ids), adapter_ids
            )
        self.assertEqual(raised.exception.status_code, 403)

    def test_attestation_payload_rejects_boolean_exit_codes_as_non_integer(self):
        adapter_ids = [f"adapter-{index}" for index in range(12)]
        payload = valid_payload(adapter_ids)
        payload["baseline_exit_code"] = False
        with self.assertRaises(ValidationError):
            AI6CIAttestationIn(**payload)

    def test_attestation_requires_all_registered_adapter_ids_and_passing_gates(self):
        adapter_ids = [f"adapter-{index}" for index in range(12)]
        payload = valid_payload(adapter_ids)
        payload["validated_adapter_ids"] = adapter_ids[:-1]
        with self.assertRaises(HTTPException) as raised:
            ai6_ci_attestation.store_ai6_ci_attestation(
                {"type": "service"}, payload, adapter_ids
            )
        self.assertEqual(raised.exception.status_code, 409)

        payload = valid_payload(adapter_ids)
        payload["candidate_sha"] = payload["baseline_sha"]
        with self.assertRaises(HTTPException) as same_sha:
            ai6_ci_attestation.store_ai6_ci_attestation(
                {"type": "service"}, payload, adapter_ids
            )
        self.assertEqual(same_sha.exception.status_code, 422)

        payload = valid_payload(adapter_ids)
        payload["baseline_exit_code"] = False
        with self.assertRaises(HTTPException) as boolean_exit:
            ai6_ci_attestation.store_ai6_ci_attestation(
                {"type": "service"}, payload, adapter_ids
            )
        self.assertEqual(boolean_exit.exception.status_code, 409)

        payload = valid_payload(adapter_ids)
        payload["candidate_javascript_exit_code"] = 1
        with self.assertRaises(HTTPException) as failed:
            ai6_ci_attestation.store_ai6_ci_attestation(
                {"type": "service"}, payload, adapter_ids
            )
        self.assertEqual(failed.exception.status_code, 409)

    def test_attestation_requires_trusted_workflow_url_and_artifact_digest(self):
        adapter_ids = [f"adapter-{index}" for index in range(12)]
        payload = valid_payload(adapter_ids)
        payload["workflow_run_url"] = "https://example.com/fake-run"
        with self.assertRaises(HTTPException) as url_error:
            ai6_ci_attestation.store_ai6_ci_attestation(
                {"type": "service"}, payload, adapter_ids
            )
        self.assertEqual(url_error.exception.status_code, 422)

        payload = valid_payload(adapter_ids)
        payload["artifact_sha256"] = "not-a-digest"
        with self.assertRaises(HTTPException) as digest_error:
            ai6_ci_attestation.store_ai6_ci_attestation(
                {"type": "service"}, payload, adapter_ids
            )
        self.assertEqual(digest_error.exception.status_code, 422)

    def test_ai6_status_surfaces_commit_bound_ci_but_not_runtime_invocation(self):
        adapter_ids = ai6_status()["canonical_adapter_coverage"]["adapter_ids"]
        attestation = {
            "commit_sha": "a" * 40,
            "workflow_run_id": 12345,
            "workflow_run_url": "https://github.com/Versal97/nexus-as/actions/runs/12345",
            "artifact_sha256": "c" * 64,
            "validated_adapter_ids": adapter_ids,
        }
        with patch("backend.app.versal_ai6.current_ai6_ci_attestation", return_value=attestation):
            status = ai6_status()
        stage = status["canonical_rollout"]["stages"][2]
        self.assertEqual(stage["status"], "completed")
        self.assertTrue(stage["all_implemented_adapters_validated"])
        self.assertEqual(stage["validated_adapter_ids"], adapter_ids)
        self.assertEqual(stage["ci_commit_sha"], "a" * 40)
        self.assertEqual(stage["runtime_validation_evidence"], "not_observed")
        self.assertEqual(stage["runtime_invocation_status"], "not_observed")
        with patch("backend.app.versal_ai6.current_ai6_ci_attestation", return_value=attestation):
            self.assertEqual(validated_adapter_ids(), adapter_ids)

    def test_ci_attestation_route_is_service_only(self):
        route = next(
            route for route in cognitive_core_router.routes
            if route.path == "/v1/cognition/ai6/ci-attestation"
        )
        dependencies = {dependency.call for dependency in route.dependant.dependencies}
        self.assertIn(auth, dependencies)

        adapter_ids = ai6_status()["canonical_adapter_coverage"]["adapter_ids"]
        body = AI6CIAttestationIn(**valid_payload(adapter_ids))
        with self.assertRaises(HTTPException) as raised:
            publish_ai6_ci_attestation(body, {"type": "user"})
        self.assertEqual(raised.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main()
