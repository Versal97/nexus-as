# VERSAL Universal Device Fabric

Version: 1.1.0 (planning, read-only discovery, and hardware reference catalog)

## What is included

- Authenticated API catalog: `GET /v1/device-fabric/platforms`.
- Authenticated status: `GET /v1/device-fabric/status`.
- Authenticated, deterministic integration planner: `POST /v1/device-fabric/plan`.\n- Authenticated 15-item hardware reference catalog: `GET /v1/device-fabric/modules`.
- WebUSB metadata discovery for compatible vendor-specific USB interfaces in supporting browsers. The browser asks the user to select a device; this feature does not open interfaces or send device commands.
- Read-only local USB inventory utility: `python scripts/versal_device_bridge.py`. It supports Linux sysfs, Windows PowerShell PnP inventory, and macOS System Profiler.

## Hardware module catalog\n\nThe API describes 15 reference designs: USB-C Universal, Bluetooth Bridge, ESP32 Core, Edge Computer, Serial Link, JTAG/SWD, Logic Analyzer, CAN Bus, Ethernet Bridge, Wi-Fi Link, NFC, GPIO Expansion, SPI/I2C, Power Monitor, and Firmware Station. These are engineering specifications, not manufactured or connected devices. iPhone compatibility is explicitly qualified per module.\n\nSee `docs/VERSAL_UNIVERSAL_BOX_SPEC_RU.md` for the staged architecture and hardware safety requirements.\n\n## Safety boundary

This release does not install software, flash firmware, unlock bootloaders, run commands on connected devices, or remotely control devices. Firmware updates must use manufacturer-signed images and official vendor tools for the exact model and hardware revision. All installation plans require explicit owner approval.

## Run the local USB inventory

```bash
python scripts/versal_device_bridge.py
python scripts/versal_device_bridge.py --json
```

The utility lists device names and non-unique USB vendor/product identifiers only. It deliberately omits serial numbers.

## API example

```http
POST /v1/device-fabric/plan
Authorization: Bearer <VERSAL access token>
Content-Type: application/json
```

```json
{
  "platform": "android",
  "device_type": "smartphone",
  "connection": "usb",
  "goal": "integrate",
  "model": "optional model name"
}
```

The response is a plan only. No device action is executed.

## Platform limitations

- iOS, iPadOS, watchOS and tvOS use Apple's approved application and distribution model; a generic permanent system agent cannot be injected over USB.
- Android integration depends on device support, app signing, user consent, and (for ADB workflows) explicit developer settings.
- Desktop systems can support a signed companion application, installed by the owner.
- Smart TVs depend on the exact vendor platform, model, SDK and distribution policy.
- USB host access depends on host hardware, OS support, device class and permissions. WebUSB is not a universal USB driver and is unavailable in some browsers, including common iPhone browser environments.

## Next engineering stages

1. Native companion applications with signed installers for desktop systems.
2. Android companion app with explicit USB/ADB permission flow.
3. Vendor SDK integrations for selected watch and TV families.
4. Per-model compatibility tests and signed update manifests.
5. Controlled installation/rollback after independent validation and explicit approval.
