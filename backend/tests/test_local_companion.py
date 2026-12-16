import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from scripts.versal_local_companion import (
    DEFAULT_HOST, create_server, load_or_create_token
)


class LocalCompanionTests(unittest.TestCase):
    def setUp(self):
        self.token = "t" * 64
        self.server = create_server(self.token, port=0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def request(self, path, token=None, method="GET", host=None):
        headers = {"Host": host or f"127.0.0.1:{self.server.server_port}"}
        if token:
            headers["Authorization"] = "Bearer " + token
        req = Request(self.base + path, headers=headers, method=method)
        try:
            with urlopen(req, timeout=3) as response:
                return response.status, json.loads(response.read())
        except HTTPError as exc:
            return exc.code, json.loads(exc.read())

    def test_health_is_minimal_and_read_only(self):
        status, body = self.request("/health")
        self.assertEqual(status, 200)
        self.assertEqual(body["mode"], "read_only")
        self.assertNotIn("token", body)

    def test_status_requires_bearer_token(self):
        status, body = self.request("/v1/status")
        self.assertEqual(status, 401)
        self.assertEqual(body["error"], "unauthorized")

    def test_status_authenticates_and_declares_no_remote_actions(self):
        status, body = self.request("/v1/status", self.token)
        self.assertEqual(status, 200)
        self.assertEqual(body["host"], "127.0.0.1")
        self.assertFalse(body["command_execution"])
        self.assertFalse(body["firmware_write"])

    def test_rejects_host_header_for_dns_rebinding_protection(self):
        status, body = self.request("/v1/status", self.token, host="attacker.example")
        self.assertEqual(status, 403)
        self.assertEqual(body["error"], "invalid_host")

    def test_write_methods_are_rejected(self):
        for method in ("POST", "PUT", "DELETE"):
            status, body = self.request("/v1/status", self.token, method)
            self.assertEqual(status, 405)
            self.assertTrue(body["read_only"])

    def test_unknown_routes_are_not_exposed(self):
        status, body = self.request("/v1/admin", self.token)
        self.assertEqual(status, 404)
        self.assertEqual(body["error"], "not_found")

    def test_network_wide_binding_is_rejected(self):
        with self.assertRaises(ValueError):
            create_server(self.token, host="0.0.0.0", port=8765)

    def test_token_is_created_once_and_reused(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / ".versal" / "token"
            first = load_or_create_token(path)
            second = load_or_create_token(path)
            self.assertEqual(first, second)
            self.assertGreaterEqual(len(first), 40)
            if __import__("os").name != "nt":
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_symlink_token_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            actual = root / "actual"
            actual.write_text("x" * 64, encoding="utf-8")
            link = root / "link"
            link.symlink_to(actual)
            with self.assertRaises(RuntimeError):
                load_or_create_token(link)


if __name__ == "__main__":
    unittest.main()
