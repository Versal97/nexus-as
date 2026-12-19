"""Regression checks for the PWA service-worker precache manifest."""
from pathlib import Path
import re
import unittest


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
SERVICE_WORKER = REPOSITORY_ROOT / "web" / "sw.js"


class ServiceWorkerPrecacheTests(unittest.TestCase):
    def test_every_precached_local_asset_exists(self):
        source = SERVICE_WORKER.read_text(encoding="utf-8")
        match = re.search(r"const FILES=\[(.*?)\];", source, re.DOTALL)
        self.assertIsNotNone(match, "Service worker must declare its FILES precache list")

        assets = re.findall(r"'([^']+)'", match.group(1))
        self.assertTrue(assets, "Precache list must not be empty")
        missing = []
        invalid = []
        for asset in assets:
            if not asset.startswith("./") or asset.startswith("../"):
                invalid.append(asset)
                continue
            relative_path = asset[2:].split("?", 1)[0]
            if not (REPOSITORY_ROOT / "web" / relative_path).is_file() and relative_path:
                missing.append(asset)

        self.assertEqual(invalid, [], f"Precache entries must be same-origin relative paths: {invalid}")
        self.assertEqual(missing, [], f"Precache entries point to missing files: {missing}")

    def test_precache_entries_are_unique_after_query_normalization(self):
        source = SERVICE_WORKER.read_text(encoding="utf-8")
        match = re.search(r"const FILES=\[(.*?)\];", source, re.DOTALL)
        self.assertIsNotNone(match)
        assets = re.findall(r"'([^']+)'", match.group(1))
        normalized = [asset.split("?", 1)[0] for asset in assets]
        duplicates = sorted({asset for asset in normalized if normalized.count(asset) > 1})
        self.assertEqual(duplicates, [], f"Duplicate precache paths: {duplicates}")


if __name__ == "__main__":
    unittest.main()
