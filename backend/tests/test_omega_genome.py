import unittest

from backend.app.omega_genome import CAPABILITY_GENOME, build_intelligence_genome
from backend.app.unified_core import router as unified_core_router


class OmegaIntelligenceGenomeTests(unittest.TestCase):
    def test_genome_declares_all_ten_directions(self):
        result = build_intelligence_genome([])
        expected = {
            "neurogenesis", "metamind", "knowledge_singularity",
            "cognitive_parliament", "worldforge", "axiom_engine",
            "experience_compiler", "sensorium", "discovery_engine",
            "intelligence_genome",
        }
        self.assertEqual(result["domain_count"], 10)
        self.assertEqual({item["id"] for item in result["domains"]}, expected)
        self.assertTrue(result["checks"]["all_ten_domains_declared"])

    def test_route_audit_reports_registration_without_claiming_end_to_end(self):
        routes = {
            route
            for domain in CAPABILITY_GENOME
            for route in domain["evidence_routes"]
        }
        result = build_intelligence_genome(routes)
        self.assertTrue(all(item["evidence"]["route_coverage"] == 1 for item in result["domains"]))
        self.assertTrue(all(item["end_to_end_verified"] is False for item in result["domains"]))
        self.assertEqual(result["checks"]["provider_calls"], 0)
        self.assertFalse(result["checks"]["production_modified"])
        self.assertFalse(result["checks"]["model_weights_changed"])

    def test_missing_routes_are_explicit(self):
        result = build_intelligence_genome({"/v1/unified-core/omega/status"})
        neurogenesis = next(item for item in result["domains"] if item["id"] == "neurogenesis")
        self.assertEqual(neurogenesis["evidence"]["registered_routes"], [])
        self.assertEqual(len(neurogenesis["evidence"]["missing_routes"]), 2)
        self.assertEqual(neurogenesis["evidence"]["route_coverage"], 0)

    def test_authenticated_genome_status_route_is_mounted(self):
        routes = {route.path: route for route in unified_core_router.routes}
        path = "/v1/unified-core/omega/genome/status"
        self.assertIn(path, routes)
        self.assertTrue(routes[path].dependant.dependencies)


if __name__ == "__main__":
    unittest.main()
