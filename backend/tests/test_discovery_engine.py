import unittest

from backend.app.main import app


class DiscoveryEngineRouterIntegrationTests(unittest.TestCase):
    def test_discovery_routes_are_mounted_on_main_application(self):
        routes = {
            (route.path, method)
            for route in app.routes
            for method in (getattr(route, "methods", None) or set())
        }

        expected = {
            ("/discovery/status", "GET"),
            ("/discovery/run", "POST"),
            ("/discovery/runs", "GET"),
        }
        self.assertTrue(expected.issubset(routes))


if __name__ == "__main__":
    unittest.main()
