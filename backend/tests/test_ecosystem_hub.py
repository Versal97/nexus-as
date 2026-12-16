import unittest
from backend.app.ecosystem_hub import build_ecosystem_status

class EcosystemStatusTests(unittest.TestCase):
    def test_counts_capabilities_and_reports_platform_gaps(self):
        snapshot = build_ecosystem_status({
            "items": [
                {"id":"chat","status":"available"},
                {"id":"learning","status":"partial"},
                {"id":"native","status":"planned"},
            ]
        }, "1.2.1")
        self.assertEqual(snapshot["capabilities"]["counts"], {
            "available":1,"partial":1,"planned":1,"blocked":0
        })
        platforms = {p["id"]:p for p in snapshot["platforms"]}
        self.assertEqual(platforms["windows"]["status"], "partial")
        self.assertEqual(platforms["android"]["status"], "planned")
        self.assertEqual(platforms["ios"]["status"], "partial")

    def test_unknown_status_is_counted_as_planned(self):
        snapshot = build_ecosystem_status({"items":[{"status":"mystery"}]}, "1.0")
        self.assertEqual(snapshot["capabilities"]["counts"]["planned"], 1)

    def test_safety_and_known_gaps_are_explicit(self):
        snapshot = build_ecosystem_status({"items":[]}, "1.0")
        self.assertFalse(snapshot["security"]["automatic_firmware_flashing"])
        self.assertFalse(snapshot["security"]["arbitrary_remote_command_execution"])
        self.assertIn("Device identity, pairing, scoped credentials and revocation",
                      snapshot["known_gaps"])

if __name__ == "__main__":
    unittest.main()
