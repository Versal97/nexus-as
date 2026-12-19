import unittest

from backend.app.device_fabric import (
    DevicePlanIn,
    HARDWARE_MODULES,
    PLATFORMS,
    build_device_plan,
    list_hardware_modules,
)


class DeviceFabricTests(unittest.TestCase):
    def test_platform_catalog_has_unique_ids(self):
        ids = [item["id"] for item in PLATFORMS]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn("watchos", ids)
        self.assertIn("webos", ids)
        self.assertIn("tizen", ids)

    def test_hardware_catalog_has_15_unique_reference_modules(self):
        ids = [item["id"] for item in HARDWARE_MODULES]
        self.assertEqual(len(ids), 15)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(list_hardware_modules()["count"], 15)
        self.assertTrue(all(
            item["maturity"] in {"reference_design", "planning_only"}
            for item in HARDWARE_MODULES
        ))

    def test_extended_transport_names_are_accepted(self):
        for connection in ("usb_c", "ble", "uart", "jtag_swd", "can", "nfc", "gpio", "spi_i2c"):
            plan = build_device_plan(DevicePlanIn(platform="linux", connection=connection))
            self.assertEqual(plan["device"]["connection"], connection)
            self.assertTrue(plan["safety"]["plan_only"])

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
