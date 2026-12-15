import unittest
from pathlib import Path


class FrontendMemoryContractTests(unittest.TestCase):
    def test_cloud_memory_delete_and_dedup_accept_numeric_database_ids(self):
        source = (Path(__file__).resolve().parents[2] / "web" / "app.js").read_text(
            encoding="utf-8"
        )
        self.assertIn(r"if(server&&token&&/^\d+$/.test(String(item.id)))", source)
        self.assertIn(r"if(existing.some(item=>/^\d+$/.test(String(item.id))", source)
        self.assertNotIn(r"/^\\d+$/.test(String(item.id))", source)


if __name__ == "__main__":
    unittest.main()
