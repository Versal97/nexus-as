import pathlib
import tempfile
import unittest

from scripts.versal_device_bridge import enumerate_usb_devices


class VersalDeviceBridgeTests(unittest.TestCase):
    def test_linux_inventory_reads_usb_ids_without_serial_numbers(self):
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp)
            device = root / "1-1"
            device.mkdir()
            (device / "idVendor").write_text("1234", encoding="utf-8")
            (device / "idProduct").write_text("abcd", encoding="utf-8")
            (device / "product").write_text("Test board", encoding="utf-8")
            (device / "manufacturer").write_text("Test maker", encoding="utf-8")
            (device / "serial").write_text("must-not-be-read", encoding="utf-8")
            rows = enumerate_usb_devices("linux", root)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["vendor_id"], "1234")
        self.assertEqual(rows[0]["product_id"], "abcd")
        self.assertEqual(rows[0]["name"], "Test board")
        self.assertNotIn("serial", rows[0])
        self.assertNotIn("must-not-be-read", str(rows))

    def test_empty_linux_inventory_is_valid(self):
        with tempfile.TemporaryDirectory() as temp:
            self.assertEqual(enumerate_usb_devices("linux", pathlib.Path(temp)), [])

    def test_unsupported_host_fails_closed(self):
        with self.assertRaises(RuntimeError):
            enumerate_usb_devices("unknown-os")


if __name__ == "__main__":
    unittest.main()
