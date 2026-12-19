"""Safe device-integration planning for the VERSAL ecosystem.

This module deliberately plans integrations only. It never flashes firmware,
installs software, executes commands on a connected device, or bypasses vendor
security controls.
"""
from typing import Literal, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from .security import auth

router = APIRouter(
    prefix="/v1/device-fabric",
    tags=["universal-device-fabric"],
    dependencies=[Depends(auth)],
)

VERSION = "1.1.0"

PLATFORMS = [
    {"id": "windows", "label": "Windows", "integration": "signed_desktop_agent", "usb_discovery": "native_bridge"},
    {"id": "macos", "label": "macOS", "integration": "signed_desktop_agent", "usb_discovery": "native_bridge"},
    {"id": "linux", "label": "Linux", "integration": "desktop_agent_or_service", "usb_discovery": "native_bridge"},
    {"id": "android", "label": "Android", "integration": "signed_android_app", "usb_discovery": "android_usb_host_or_adb_with_consent"},
    {"id": "ios", "label": "iOS", "integration": "app_store_or_supported_distribution", "usb_discovery": "not_available_to_web_app"},
    {"id": "ipados", "label": "iPadOS", "integration": "app_store_or_supported_distribution", "usb_discovery": "not_available_to_web_app"},
    {"id": "watchos", "label": "watchOS", "integration": "paired_watch_app", "usb_discovery": "vendor_managed"},
    {"id": "tvos", "label": "tvOS", "integration": "app_store_app", "usb_discovery": "vendor_managed"},
    {"id": "android_tv", "label": "Android TV", "integration": "signed_tv_app_or_vendor_sdk", "usb_discovery": "model_dependent"},
    {"id": "webos", "label": "LG webOS TV", "integration": "webos_app_or_vendor_sdk", "usb_discovery": "model_dependent"},
    {"id": "tizen", "label": "Samsung Tizen TV", "integration": "tizen_app_or_vendor_sdk", "usb_discovery": "model_dependent"},
    {"id": "unknown", "label": "Не определено", "integration": "identify_before_install", "usb_discovery": "host_dependent"},
]

PLATFORM_BY_ID = {item["id"]: item for item in PLATFORMS}

# Reference designs, not claims that physical adapters have been manufactured.
# iPhone support describes the app/OS integration boundary, not unrestricted USB access.
HARDWARE_MODULES = [
    {"id": "usb-c-universal", "name": "USB-C Universal", "transports": ["usb-c", "usb-a", "otg"], "purpose": "Подключение совместимой периферии и USB-хабов.", "iphone": "external_accessory_or_supported_host_access", "maturity": "reference_design"},
    {"id": "bluetooth-bridge", "name": "Bluetooth Bridge", "transports": ["bluetooth", "ble"], "purpose": "Обнаружение и обмен данными с выбранными BLE-аксессуарами.", "iphone": "core_bluetooth_or_accessory_setup_kit", "maturity": "reference_design"},
    {"id": "esp32-core", "name": "ESP32 Core", "transports": ["wifi", "ble", "gpio", "uart", "spi", "i2c"], "purpose": "Контроллер датчиков, автоматики и прототипов.", "iphone": "companion_link_required", "maturity": "reference_design"},
    {"id": "edge-computer", "name": "Edge Computer", "transports": ["ethernet", "wifi", "usb"], "purpose": "Отдельный вычислительный узел для локальных задач ИИ.", "iphone": "network_companion_required", "maturity": "reference_design"},
    {"id": "serial-link", "name": "Serial Link", "transports": ["uart", "usb-serial"], "purpose": "Диагностика совместимых контроллеров через UART.", "iphone": "external_bridge_required", "maturity": "reference_design"},
    {"id": "jtag-swd", "name": "JTAG / SWD", "transports": ["jtag", "swd"], "purpose": "Отладка и программирование поддерживаемых микроконтроллеров.", "iphone": "desktop_or_edge_host_required", "maturity": "reference_design"},
    {"id": "logic-analyzer", "name": "Logic Analyzer", "transports": ["usb"], "purpose": "Пассивный анализ цифровых сигналов.", "iphone": "desktop_or_edge_host_required", "maturity": "reference_design"},
    {"id": "can-bus", "name": "CAN Bus", "transports": ["can", "can-fd", "usb"], "purpose": "Чтение диагностики совместимых автомобильных и промышленных шин.", "iphone": "isolated_bridge_required", "maturity": "reference_design"},
    {"id": "ethernet-bridge", "name": "Ethernet Bridge", "transports": ["ethernet", "usb-ethernet"], "purpose": "Сетевое соединение с локальными устройствами.", "iphone": "supported_adapter_and_app_required", "maturity": "reference_design"},
    {"id": "wifi-link", "name": "Wi-Fi Link", "transports": ["wifi"], "purpose": "Работа с устройствами в локальной сети.", "iphone": "network_framework_or_vendor_api", "maturity": "reference_design"},
    {"id": "nfc-module", "name": "NFC Module", "transports": ["nfc"], "purpose": "Чтение поддерживаемых NFC-меток и сценарии автоматизации.", "iphone": "core_nfc_supported_operations_only", "maturity": "reference_design"},
    {"id": "gpio-expansion", "name": "GPIO Expansion", "transports": ["gpio"], "purpose": "Управление низковольтными датчиками и исполнительными модулями.", "iphone": "external_controller_required", "maturity": "reference_design"},
    {"id": "spi-i2c", "name": "SPI / I2C", "transports": ["spi", "i2c"], "purpose": "Связь с совместимыми микросхемами и сенсорами.", "iphone": "external_controller_required", "maturity": "reference_design"},
    {"id": "power-monitor", "name": "Power Monitor", "transports": ["usb-c-pd", "i2c"], "purpose": "Измерение напряжения, тока и энергопотребления; без подачи опасных уровней.", "iphone": "meter_accessory_required", "maturity": "reference_design"},
    {"id": "firmware-station", "name": "Firmware Station", "transports": ["usb", "uart", "jtag", "swd"], "purpose": "Проверка хеша, подписи, совместимости, резервной копии и плана отката.", "iphone": "desktop_or_edge_host_required", "maturity": "planning_only"},
]
HARDWARE_MODULE_BY_ID = {item["id"]: item for item in HARDWARE_MODULES}


class DevicePlanIn(BaseModel):
    platform: Literal[
        "windows", "macos", "linux", "android", "ios", "ipados",
        "watchos", "tvos", "android_tv", "webos", "tizen", "unknown",
    ]
    device_type: Literal[
        "laptop", "desktop", "smartphone", "smartwatch", "television",
        "tablet", "embedded", "other",
    ] = "other"
    connection: Literal["usb", "usb_c", "usb_a", "wifi", "bluetooth", "ble", "ethernet", "uart", "jtag_swd", "can", "nfc", "gpio", "spi_i2c", "unknown"] = "unknown"
    goal: Literal["integrate", "local_agent", "firmware_update", "diagnostics"] = "integrate"
    model: Optional[str] = Field(default=None, max_length=120)


def build_device_plan(body: DevicePlanIn) -> dict:
    platform = PLATFORM_BY_ID[body.platform]
    steps = [
        "Определить точную модель и аппаратную ревизию.",
        "Проверить официальные интерфейсы, SDK и ограничения производителя.",
        "Выбрать совместимый способ интеграции и минимальные разрешения.",
        "Проверить подпись, происхождение и совместимость устанавливаемого компонента.",
        "Получить явное подтверждение владельца перед любыми изменениями.",
        "Проверить работу и предусмотреть отключение или откат компонента.",
    ]

    if body.goal == "firmware_update":
        method = "vendor_signed_firmware_only"
        availability = "manufacturer_dependent"
        warning = (
            "Универсальная прошивка недоступна. Допускаются только официальные "
            "образы производителя для точной модели и аппаратной ревизии."
        )
    elif body.platform in {"windows", "macos", "linux"}:
        method = "signed_local_companion"
        availability = "supported_with_user_installation"
        warning = (
            "USB используется для обнаружения или передачи данных; установка "
            "локального агента выполняется штатным установщиком с разрешением владельца."
        )
    elif body.platform == "android":
        method = "signed_android_companion"
        availability = "supported_with_device_and_user_consent"
        warning = (
            "Установка приложения возможна штатным способом. ADB/USB debugging "
            "требует явного включения и подтверждения на самом устройстве."
        )
    elif body.platform in {"ios", "ipados", "watchos", "tvos"}:
        method = "official_platform_distribution"
        availability = "platform_restricted"
        warning = (
            "Нельзя произвольно внедрить постоянный системный агент через USB. "
            "Используется официальная модель приложений и разрешённые интерфейсы."
        )
    elif body.platform in {"android_tv", "webos", "tizen"}:
        method = "vendor_tv_app_or_sdk"
        availability = "model_and_vendor_dependent"
        warning = (
            "Интеграция зависит от модели телевизора, SDK и правил производителя; "
            "USB не гарантирует установку приложения."
        )
    else:
        method = "identify_and_assess"
        availability = "unknown_until_identified"
        warning = "Сначала необходимо определить устройство и подтвердить поддерживаемый способ связи."

    if body.goal == "diagnostics":
        steps = steps[:3] + ["Выполнить только чтение доступных диагностических сведений."]
    if body.goal == "local_agent" and body.platform in {"ios", "ipados", "watchos", "tvos"}:
        availability = "platform_restricted"
    return {
        "version": VERSION,
        "device": {
            "platform": body.platform,
            "platform_label": platform["label"],
            "device_type": body.device_type,
            "connection": body.connection,
            "model": body.model,
        },
        "integration": {
            "method": method,
            "availability": availability,
            "steps": steps,
            "warning": warning,
        },
        "safety": {
            "plan_only": True,
            "actions_performed": False,
            "firmware_written": False,
            "software_installed": False,
            "requires_owner_approval": True,
            "vendor_security_bypass": False,
            "rollback_required": True,
        },
    }


@router.get("/status")
def device_fabric_status():
    return {
        "name": "VERSAL UNIVERSAL DEVICE FABRIC",
        "version": VERSION,
        "status": "planning_available",
        "capabilities": [
            "platform_compatibility_catalog",
            "hardware_module_reference_catalog",
            "device_integration_planning",
            "owner_approval_gates",
            "vendor_signed_firmware_policy",
        ],
        "not_yet_available": [
            "automatic_native_usb_discovery_from_cloud",
            "cross_platform_agent_installation",
            "universal_firmware_flashing",
            "physical_hardware_modules",
            "remote_device_control",
        ],
        "execution": "plan_only",
    }


@router.get("/platforms")
def list_device_platforms():
    return {"version": VERSION, "items": PLATFORMS}


@router.get("/modules")
def list_hardware_modules():
    return {
        "version": VERSION,
        "count": len(HARDWARE_MODULES),
        "items": HARDWARE_MODULES,
        "note": "Каталог проектных спецификаций. Физические адаптеры не изготовлены и не подключены автоматически.",
    }


@router.post("/plan")
def create_device_integration_plan(body: DevicePlanIn):
    return build_device_plan(body)
