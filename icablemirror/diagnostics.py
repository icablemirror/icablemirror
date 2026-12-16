"""Rozpoznaje, dlaczego iPhone nie jest widoczny. Niczego nie instaluje ani nie zmienia."""

from __future__ import annotations

import ctypes
import re
import socket
import winreg
from dataclasses import dataclass

from .i18n import tr

STORE_PAGE = "ms-windows-store://pdp/?ProductId=9NP83LWLPZ9K"
APPLE_DEVICES = "shell:AppsFolder\\AppleInc.AppleDevices_nzyj5cx40ttqa!App"

_PACKAGES = (
    r"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\Repository\Packages"
)
_CLASSIC_SERVICE = r"SYSTEM\CurrentControlSet\Services\Apple Mobile Device Service"
_IPHONE = re.compile(r"USB\\VID_05AC&PID_12[9A][0-9A-F]", re.IGNORECASE)
_DRIVERS = {"winusb", "usbaapl", "usbaapl64"}


@dataclass(frozen=True)
class Diagnosis:
    status: str
    action: str | None = None  # adres otwierany klawiszem Enter


def diagnose() -> Diagnosis:
    if not service_running():
        if store_app_installed():
            return Diagnosis(tr("Usługa Apple nie działa. Naciśnij Enter, aby otworzyć Apple Devices"), APPLE_DEVICES)
        if classic_service_installed():
            return Diagnosis(tr("Usługa Apple nie działa. Uruchom iTunes"))
        return Diagnosis(tr("Brak Apple Devices. Naciśnij Enter, aby otworzyć stronę w Microsoft Store"), STORE_PAGE)
    devices = connected_iphones()
    if not devices:
        return Diagnosis(tr("Podłącz iPhone'a kablem USB"))
    if not any(driver_of(device) in _DRIVERS for device in devices):
        return Diagnosis(tr("Windows widzi iPhone'a, ale brakuje sterownika Apple. Podłącz telefon ponownie"))
    return Diagnosis(tr("Odblokuj iPhone'a i wybierz Zaufaj"))


def service_running() -> bool:
    try:
        with socket.create_connection(("127.0.0.1", 27015), timeout=0.5):
            return True
    except OSError:
        return False


def store_app_installed() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _PACKAGES) as key:
            count = winreg.QueryInfoKey(key)[0]
            return any(winreg.EnumKey(key, i).startswith("AppleInc.AppleDevices_") for i in range(count))
    except OSError:
        return False


def classic_service_installed() -> bool:
    try:
        winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _CLASSIC_SERVICE).Close()
        return True
    except OSError:
        return False


def connected_iphones() -> list[str]:
    """Identyfikatory podłączonych iPhone'ów i ich interfejsów USB według Windows."""
    cfgmgr = ctypes.WinDLL("cfgmgr32")
    only_usb_present = 0x1 | 0x100
    size = ctypes.c_ulong()
    if cfgmgr.CM_Get_Device_ID_List_SizeW(ctypes.byref(size), "USB", only_usb_present):
        return []
    buffer = ctypes.create_unicode_buffer(size.value)
    if cfgmgr.CM_Get_Device_ID_ListW("USB", buffer, size, only_usb_present):
        return []
    return [device for device in buffer[:].split("\0") if _IPHONE.match(device)]


def driver_of(device: str) -> str:
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf"SYSTEM\CurrentControlSet\Enum\{device}") as key:
            return str(winreg.QueryValueEx(key, "Service")[0]).lower()
    except OSError:
        return ""
