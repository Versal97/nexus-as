import unittest
from types import SimpleNamespace

from backend.app.capability_registry import build_capability_registry


class CapabilityRegistryTests(unittest.TestCase):
    def test_registered_routes_are_reported_with_timestamp_and_source(self):
        snapshot = build_capability_registry(
            [SimpleNamespace(path="/v1/chat"), SimpleNamespace(path="/v1/documents/analyze")],
            checked_at="2026-12-14T18:00:00+00:00",
        )
        self.assertEqual(snapshot["source"], "live_openapi_path_table_and_github_actions")
        self.assertEqual(snapshot["checked_at"], "2026-12-14T18:00:00+00:00")
        items = {item["id"]: item for item in snapshot["items"]}
        self.assertEqual(items["conversation"]["status"], "available")
        self.assertEqual(items["documents"]["status"], "available")
        self.assertEqual(items["conversation"]["verification"]["route_registration"], "passed")

    def test_speech_capability_reports_local_synthesis_and_cloud_transcription_boundary(self):
        paths = ["/v1/audio/transcribe", "/v1/audio/speech/control"]
        snapshot = build_capability_registry(paths, provider_configured=False)
        speech = next(item for item in snapshot["items"] if item["id"] == "speech")
        self.assertEqual(speech["status"], "partial")
        self.assertEqual(speech["registered_endpoints"], paths)
        self.assertNotIn("/v1/audio/speech", speech["endpoints"])
        self.assertIn("локальным синтезатором iPhone/Safari", speech["execution"])
        self.assertTrue(any("может требовать внешнюю квоту" in item for item in speech["conditions"]))

    def test_mind_forge_and_research_cycle_routes_are_visible(self):
        paths = [
            "/v1/knowledge/research",
            "/v1/knowledge/autonomous-research",
            "/v1/knowledge/items",
            "/v1/knowledge/items/{item_id}/decision",
            "/v1/mind-forge/status",
            "/v1/mind-forge/synthesize",
            "/v1/mind-forge/from-knowledge",
            "/v1/mind-forge/items",
            "/v1/mind-forge/items/{item_id}/critique",
            "/v1/mind-forge/items/{item_id}/decision",
            "/v1/mind-forge/research-cycle",
        ]
        snapshot = build_capability_registry(paths)
        items = {item["id"]: item for item in snapshot["items"]}
        for capability in ("knowledge_research", "mind_forge", "research_cycle"):
            self.assertEqual(items[capability]["status"], "available")
            self.assertEqual(items[capability]["missing_endpoints"], [])
            self.assertEqual(items[capability]["verification"]["route_registration"], "passed")

    def test_open_ended_intelligence_growth_routes_are_registered(self):
        paths = [
            "/v1/intelligence/open-ended/status",
            "/v1/intelligence/open-ended/progress",
            "/v1/intelligence/open-ended/improvement-plan",
            "/v1/intelligence/open-ended/cycle",
            "/v1/intelligence/open-ended/cycle/{cycle_id}/results",
            "/v1/intelligence/open-ended/history",
        ]
        snapshot = build_capability_registry(paths)
        item = next(
            item for item in snapshot["items"]
            if item["id"] == "open_ended_intelligence"
        )
        self.assertEqual(item["status"], "available")
        self.assertEqual(item["missing_endpoints"], [])
        self.assertIn("/v1/intelligence/open-ended/progress", item["registered_endpoints"])
        self.assertIn("/v1/intelligence/open-ended/progress", item["endpoints"])
        self.assertEqual(item["verification"]["route_registration"], "passed")

    def test_scientific_experiment_history_routes_are_registered(self):
        paths = [
            "/v1/scientific-lab/status",
            "/v1/scientific-lab/simulate",
            "/v1/scientific-lab/experiments",
            "/v1/scientific-lab/experiments/{experiment_id}",
            "/v1/scientific-lab/experiments/{experiment_id}/review",
        ]
        snapshot = build_capability_registry(paths)
        item = next(item for item in snapshot["items"] if item["id"] == "scientific_modeling")
        self.assertEqual(item["status"], "available")
        self.assertEqual(item["missing_endpoints"], [])
        self.assertEqual(item["verification"]["route_registration"], "passed")

    def test_missing_research_cycle_route_is_not_reported_as_available(self):
        snapshot = build_capability_registry([])
        cycle = next(item for item in snapshot["items"] if item["id"] == "research_cycle")
        self.assertEqual(cycle["status"], "planned")
        self.assertEqual(cycle["verification"]["route_registration"], "not_registered")

    def test_provider_dependent_capabilities_are_downgraded_when_unconfigured(self):
        paths = [
            "/v1/knowledge/research",
            "/v1/knowledge/autonomous-research",
            "/v1/knowledge/items",
            "/v1/knowledge/items/{item_id}/decision",
            "/v1/mind-forge/status",
            "/v1/mind-forge/synthesize",
            "/v1/mind-forge/from-knowledge",
            "/v1/mind-forge/items",
            "/v1/mind-forge/items/{item_id}/critique",
            "/v1/mind-forge/items/{item_id}/decision",
            "/v1/mind-forge/research-cycle",
        ]
        snapshot = build_capability_registry(paths, provider_configured=False)
        items = {item["id"]: item for item in snapshot["items"]}
        for capability in ("knowledge_research", "mind_forge", "research_cycle"):
            self.assertEqual(items[capability]["status"], "partial")
            self.assertEqual(items[capability]["provider_state"], "missing")
            self.assertEqual(items[capability]["verification"]["route_registration"], "passed")

    def test_provider_key_is_not_misreported_as_live_connectivity(self):
        paths = [
            "/v1/mind-forge/status", "/v1/mind-forge/synthesize",
            "/v1/mind-forge/from-knowledge", "/v1/mind-forge/items",
            "/v1/mind-forge/items/{item_id}/critique",
            "/v1/mind-forge/items/{item_id}/decision",
        ]
        snapshot = build_capability_registry(paths, provider_configured=True)
        item = next(item for item in snapshot["items"] if item["id"] == "mind_forge")
        self.assertEqual(item["provider_state"], "configured_not_connectivity_tested")
        self.assertEqual(item["status"], "available")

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

    def test_coding_workspace_is_reported_as_partial_not_planning_only(self):
        paths = [
            "/v1/agent/plan",
            "/v1/agent/execute-step",
            "/v1/workspaces/status",
            "/v1/workspaces",
            "/v1/workspaces/{project_id}",
        ]
        snapshot = build_capability_registry(paths)
        coding = next(item for item in snapshot["items"] if item["id"] == "coding")
        self.assertEqual(coding["status"], "partial")
        self.assertEqual(coding["registered_endpoints"], paths)
        self.assertEqual(coding["missing_endpoints"], [])
        self.assertEqual(coding["verification"]["route_registration"], "passed")
        self.assertIn("не запускает произвольный код", coding["execution"])

    def test_offline_document_extraction_is_reported_from_registered_routes(self):
        paths = ["/v1/files", "/v1/files/{file_id}/extract"]
        snapshot = build_capability_registry(paths, provider_configured=False)
        item = next(item for item in snapshot["items"] if item["id"] == "offline_document_extraction")
        self.assertEqual(item["status"], "available")
        self.assertEqual(item["registered_endpoints"], paths)
        self.assertEqual(item["missing_endpoints"], [])
        self.assertEqual(item["verification"]["route_registration"], "passed")
        self.assertIn("без облачной модели", item["execution"])

    def test_browser_automation_is_truthfully_reported_as_planned(self):
        snapshot = build_capability_registry([])
        browser = next(item for item in snapshot["items"] if item["id"] == "browser_automation")
        self.assertEqual(browser["status"], "planned")
        self.assertEqual(browser["status_label"], "Только планирование")
        self.assertEqual(browser["registered_endpoints"], [])
        self.assertEqual(browser["missing_endpoints"], [])
        self.assertEqual(browser["verification"]["route_registration"], "not_registered")
        self.assertIn("не управляет браузером", browser["execution"])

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



    def test_intelligence_core_modules_are_registered_truthfully(self):
        paths = [
            "/v1/cognitive/council/status", "/v1/cognitive/council",
            "/v1/chat",
            "/v1/knowledge/items/{item_id}/audit", "/v1/knowledge/audits",
            "/v1/workspaces/status", "/v1/workspaces", "/v1/workspaces/{project_id}",
        ]
        snapshot = build_capability_registry(paths, provider_configured=True)
        items = {item["id"]: item for item in snapshot["items"]}
        for capability in ("cognitive_council", "answer_verification", "knowledge_auditor", "project_workspaces"):
            self.assertIn(capability, items)
            self.assertEqual(items[capability]["verification"]["route_registration"], "passed")
        self.assertEqual(items["project_workspaces"]["status"], "available")
        self.assertEqual(items["cognitive_council"]["status"], "partial")
        self.assertEqual(items["answer_verification"]["status"], "partial")
        self.assertEqual(items["knowledge_auditor"]["status"], "partial")

if __name__ == "__main__":
    unittest.main()
