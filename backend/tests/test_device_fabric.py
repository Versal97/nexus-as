import unittest

from backend.app.device_fabric import DevicePlanIn, build_device_plan, PLATFORMS


class DeviceFabricTests(unittest.TestCase):
    def test_platform_catalog_has_unique_ids(self):
        ids = [item["id"] for item in PLATFORMS]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn("watchos", ids)
        self.assertIn("webos", ids)
        self.assertIn("tizen", ids)

    def test_desktop_uses_signed_companion_and_is_plan_only(self):
        result = build_device_plan(DevicePlanIn(
            platform="windows", device_type="laptop", connection="usb"
        ))
        self.assertEqual(result["integration"]["method"], "signed_local_companion")
        self.assertTrue(result["safety"]["plan_only"])
        self.assertFalse(result["safety"]["software_installed"])
        self.assertFalse(result["safety"]["firmware_written"])

    def test_ios_does_not_claim_usb_system_installation(self):
        result = build_device_plan(DevicePlanIn(
            platform="ios", device_type="smartphone", connection="usb", goal="local_agent"
        ))
        self.assertEqual(result["integration"]["method"], "official_platform_distribution")
        self.assertEqual(result["integration"]["availability"], "platform_restricted")

    def test_android_requires_explicit_debugging_consent(self):
        result = build_device_plan(DevicePlanIn(
            platform="android", device_type="smartphone", connection="usb"
        ))
        self.assertIn("явного включения", result["integration"]["warning"])

    def test_firmware_is_vendor_signed_only(self):
        for platform in ("windows", "android", "ios", "tizen", "unknown"):
            result = build_device_plan(DevicePlanIn(platform=platform, goal="firmware_update"))
            self.assertEqual(result["integration"]["method"], "vendor_signed_firmware_only")
            self.assertFalse(result["safety"]["firmware_written"])
            self.assertTrue(result["safety"]["requires_owner_approval"])

    def test_tv_integration_is_vendor_dependent(self):
        result = build_device_plan(DevicePlanIn(
            platform="webos", device_type="television", connection="usb"
        ))
        self.assertEqual(result["integration"]["method"], "vendor_tv_app_or_sdk")
        self.assertEqual(result["integration"]["availability"], "model_and_vendor_dependent")


if __name__ == "__main__":
    unittest.main()
