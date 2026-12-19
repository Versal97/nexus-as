import re
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "web"


def _local_asset_path(value: str) -> Path | None:
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc or not parsed.path:
        return None
    return WEB / parsed.path.removeprefix("./").lstrip("/")


class _AssetParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.assets = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "script" and attrs.get("src"):
            self.assets.append(attrs["src"])
        elif tag == "img" and attrs.get("src"):
            self.assets.append(attrs["src"])
        elif tag == "link" and "stylesheet" in attrs.get("rel", "").split() and attrs.get("href"):
            self.assets.append(attrs["href"])


class ServiceWorkerAssetTests(unittest.TestCase):
    def test_every_precache_entry_exists(self):
        source = (WEB / "sw.js").read_text(encoding="utf-8")
        match = re.search(r"const\\s+FILES\\s*=\\s*\\[(.*?)\\];", source, re.S)
        self.assertIsNotNone(match, "Service worker FILES array was not found")
        entries = re.findall(r"['\\"]([^'\\"]+)['\\"]", match.group(1))
        missing = [
            entry for entry in entries
            if (path := _local_asset_path(entry)) is not None and not path.exists()
        ]
        self.assertEqual(missing, [], "Missing service-worker precache assets")

    def test_local_html_script_stylesheet_and_image_assets_exist(self):
        parser = _AssetParser()
        parser.feed((WEB / "index.html").read_text(encoding="utf-8"))
        missing = [
            asset for asset in parser.assets
            if (path := _local_asset_path(asset)) is not None and not path.exists()
        ]
        self.assertEqual(missing, [], "Missing local assets referenced by index.html")


if __name__ == "__main__":
    unittest.main()
