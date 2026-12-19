"""Regression tests for local frontend assets referenced by the PWA."""
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.parse import urlsplit
import unittest

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "web"


class StylesheetLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() != "link":
            return
        values = dict(attrs)
        rel = values.get("rel", "").lower().split()
        href = values.get("href", "")
        if "stylesheet" in rel and href:
            self.hrefs.append(href)


def local_asset_path(value):
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc or not parsed.path:
        return None
    path = (WEB / parsed.path.removeprefix("./").lstrip("/")).resolve()
    if WEB.resolve() not in path.parents and path != WEB.resolve():
        return None
    return path


class FrontendLocalAssetTests(unittest.TestCase):
    def test_local_stylesheet_links_resolve_to_existing_files(self):
        parser = StylesheetLinks()
        parser.feed((WEB / "index.html").read_text(encoding="utf-8"))
        self.assertTrue(parser.hrefs, "index.html must reference stylesheets")
        missing = [
            href for href in parser.hrefs
            if (path := local_asset_path(href)) is not None and not path.is_file()
        ]
        self.assertEqual(missing, [], "Broken local stylesheet links in index.html")

    def test_service_worker_precache_entries_exist(self):
        source = (WEB / "sw.js").read_text(encoding="utf-8")
        match = re.search(r"const\\s+FILES\\s*=\\s*\\[(.*?)\\];", source, re.S)
        self.assertIsNotNone(match, "Service worker FILES array was not found")
        entries = re.findall(r"""['"]([^'"]+)['"]""", match.group(1))
        self.assertTrue(entries, "Service worker precache list must not be empty")
        missing = [
            entry for entry in entries
            if (path := local_asset_path(entry)) is not None and not path.is_file()
        ]
        self.assertEqual(missing, [], "Missing local service-worker precache assets")


if __name__ == "__main__":
    unittest.main()
