"""Regression checks for local frontend stylesheet assets."""
from html.parser import HTMLParser
from pathlib import Path
import unittest
from urllib.parse import urlsplit


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
WEB_ROOT = REPOSITORY_ROOT / "web"
INDEX_HTML = WEB_ROOT / "index.html"


class StylesheetLinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stylesheets = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() != "link":
            return
        values = {key.lower(): value for key, value in attrs if key}
        rel = (values.get("rel") or "").lower().split()
        href = values.get("href")
        if "stylesheet" in rel and href:
            self.stylesheets.append(href)


class FrontendLocalAssetTests(unittest.TestCase):
    def test_every_local_stylesheet_link_resolves(self):
        parser = StylesheetLinkParser()
        parser.feed(INDEX_HTML.read_text(encoding="utf-8"))
        self.assertTrue(parser.stylesheets, "index.html must declare stylesheets")

        missing = []
        for href in parser.stylesheets:
            parsed = urlsplit(href)
            if parsed.scheme or parsed.netloc or href.startswith("//"):
                continue
            relative = parsed.path.lstrip("/")
            target = WEB_ROOT / relative
            if not target.is_file():
                missing.append(href)

        self.assertEqual(
            missing,
            [],
            f"Stylesheet links point to missing local files: {missing}",
        )


if __name__ == "__main__":
    unittest.main()
