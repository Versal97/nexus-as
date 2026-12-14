import unittest
from types import SimpleNamespace

from backend.app.capability_registry import build_capability_registry


class CapabilityRegistryTests(unittest.TestCase):
    def test_registered_routes_are_reported_with_timestamp_and_source(self):
        snapshot = build_capability_registry(
            [SimpleNamespace(path="/v1/chat"), SimpleNamespace(path="/v1/documents/analyze")],
            checked_at="2026-12-14T18:00:00+00:00",
        )
        self.assertEqual(snapshot["source"], "live_fastapi_route_table_and_github_actions")
        self.assertEqual(snapshot["checked_at"], "2026-12-14T18:00:00+00:00")
        items = {item["id"]: item for item in snapshot["items"]}
        self.assertEqual(items["conversation"]["status"], "available")
        self.assertEqual(items["documents"]["status"], "available")
        self.assertEqual(items["conversation"]["verification"]["route_registration"], "passed")

    def test_successful_ci_is_exposed_as_external_evidence(self):
        snapshot = build_capability_registry(
            [SimpleNamespace(path="/v1/evolution/engine/status")],
            ci_status={
                "state": "available",
                "latest_run": {"status": "completed", "conclusion": "success"},
                "last_successful_run": {"updated_at": "2026-12-14T18:00:00Z"},
            },
        )
        evolution = next(item for item in snapshot["items"] if item["id"] == "evolution")
        self.assertEqual(evolution["last_successful_test_at"], "2026-12-14T18:00:00Z")
        self.assertEqual(evolution["test_evidence"][0]["latest_result"], "success")

    def test_planning_only_capability_never_becomes_executable(self):
        snapshot = build_capability_registry([SimpleNamespace(path="/v1/chat")])
        coding = next(item for item in snapshot["items"] if item["id"] == "coding")
        self.assertEqual(coding["status"], "planned")
        self.assertEqual(coding["registered_endpoints"], [])
        self.assertEqual(coding["verification"]["route_registration"], "not_registered")

    def test_missing_route_downgrades_capability(self):
        snapshot = build_capability_registry([SimpleNamespace(path="/v1/images")])
        images = next(item for item in snapshot["items"] if item["id"] == "images")
        self.assertEqual(images["status"], "partial")
        self.assertEqual(images["missing_endpoints"], ["/v1/images/edit"])

    def test_runtime_does_not_invent_ci_success(self):
        snapshot = build_capability_registry([])
        for item in snapshot["items"]:
            self.assertIsNone(item["last_successful_test_at"])
            self.assertEqual(item["verification"]["automated_test_result"], "not_reported_by_runtime")


if __name__ == "__main__":
    unittest.main()
