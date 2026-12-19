import re
import unittest
from pathlib import Path
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "web"


def _local_asset_path(value: str) -> Path | None:
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc or not parsed.path:
        return None
    return WEB / parsed.path.removeprefix("./").lstrip("/")


class ServiceWorkerAssetTests(unittest.TestCase):
    def test_every_precache_entry_exists(self):
        source = (WEB / "sw.js").read_text(encoding="utf-8")
        match = re.search(r"const\s+FILES\s*=\s*\[(.*?)\];", source, re.S)
        self.assertIsNotNone(match, "Service worker FILES array was not found")
        entries = re.findall(r"""['"]([^'"]+)['"]""", match.group(1))
        missing = [
            entry for entry in entries
            if (path := _local_asset_path(entry)) is not None and not path.exists()
        ]
        self.assertEqual(missing, [], "Missing service-worker precache assets")


if __name__ == "__main__":
    unittest.main()
