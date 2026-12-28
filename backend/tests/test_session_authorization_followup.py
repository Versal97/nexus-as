"""Route-wiring regressions for remaining session-scoped cognition endpoints."""
import unittest

from backend.app import (
    companion_cycle,
    consciousness_core,
    proactive_dialogue,
    research_cycle,
)
from backend.app.security import auth
from backend.app.session_authorization import account_session_auth


def _route_dependencies(router, endpoint_name):
    route = next(
        route
        for route in router.routes
        if getattr(route.endpoint, "__name__", None) == endpoint_name
    )
    return {dependency.call for dependency in route.dependant.dependencies}


class RemainingSessionRouteWiringTests(unittest.TestCase):
    def test_session_bearing_routes_use_account_session_guard(self):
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
                self.assertIn(
                    account_session_auth,
                    _route_dependencies(router, endpoint_name),
                )

    def test_account_owned_consciousness_routes_keep_legacy_auth(self):
        dependencies = _route_dependencies(
            consciousness_core.router, "consciousness_state"
        )
        self.assertIn(auth, dependencies)
        self.assertNotIn(account_session_auth, dependencies)


if __name__ == "__main__":
    unittest.main()
