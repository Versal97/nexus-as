import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from scripts.versal_cloud_agent import (
    fetch_device_status, load_device_token, validate_api_url
)


class CloudAgentTests(unittest.TestCase):
    def test_api_url_requires_https_origin(self):
        self.assertEqual(validate_api_url("https://api.example.test/"), "https://api.example.test")
        for value in ("http://api.example.test", "https://user:pass@example.test",
                      "https://example.test/path", "https://example.test/?x=1"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_api_url(value)

    def test_token_file_requires_private_permissions_and_device_prefix(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "device-token"
            path.write_text("vdev_" + "x" * 64, encoding="utf-8")
            if os.name != "nt":
                path.chmod(0o600)
            self.assertTrue(load_device_token(path).startswith("vdev_"))
            if os.name != "nt":
                path.chmod(0o644)
                with self.assertRaises(RuntimeError):
                    load_device_token(path)

    def test_symlink_token_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "target"
            target.write_text("vdev_" + "x" * 64, encoding="utf-8")
            link = root / "link"
            link.symlink_to(target)
            with self.assertRaises(RuntimeError):
                load_device_token(link)

    def test_status_request_is_get_and_sends_bearer_token(self):
        token = "vdev_" + "x" * 64
        response = Mock()
        response.status = 200
        response.read.return_value = json.dumps({
            "device_id": "device-1", "status": "active",
            "capabilities": ["status"], "remote_commands": False,
            "firmware_write": False, "cloud_sync": False,
        }).encode()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        opener = Mock()
        opener.open.return_value = response

        result = fetch_device_status("https://api.example.test", token, opener=opener)
        request = opener.open.call_args.args[0]
        self.assertEqual(request.method, "GET")
        self.assertEqual(request.get_header("Authorization"), "Bearer " + token)
        self.assertEqual(result["device_id"], "device-1")
        self.assertFalse(result["remote_commands"])
        self.assertFalse(result["firmware_write"])

    def test_invalid_token_is_rejected_before_network(self):
        opener = Mock()
        with self.assertRaises(ValueError):
            fetch_device_status("https://api.example.test", "not-a-device-token", opener=opener)
        opener.open.assert_not_called()

    def test_inactive_or_invalid_response_fails_closed(self):
        response = Mock()
        response.status = 200
        response.read.return_value = b'{"status":"pending"}'
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        opener = Mock()
        opener.open.return_value = response
        with self.assertRaises(RuntimeError):
            fetch_device_status("https://api.example.test", "vdev_" + "x" * 64, opener=opener)


if __name__ == "__main__":
    unittest.main()
