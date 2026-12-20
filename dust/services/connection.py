"""The USB link to the iPhone, and simple reads from it."""

import asyncio

from ..tools import device, usb
from ..tools.device import DeviceError  # noqa: F401 - modules catch it from here

# The background `usbipd attach`, owned here. __main__ calls release() when Dust ends.
_attach = None


def needs_usbipd() -> bool:
    return usb.is_wsl()


def usbipd_installed() -> bool:
    return bool(usb.usbipd_exe())


def find_iphones() -> list:
    """Apple devices plugged into Windows."""
    return usb.list_apple()


def share(dev, force: bool = False) -> None:
    """Share the device with WSL (Windows admin prompt). Use refresh() to see if it worked."""
    usb.bind(dev.busid, force=force)


def refresh(dev):
    """The device's current entry, or the old one if it's no longer listed."""
    return next((d for d in usb.list_apple() if d.busid == dev.busid), dev)


def attach(busid: str) -> None:
    """Keep the device attached to WSL until release()."""
    global _attach
    if _attach is None or not _attach.running():
        _attach = usb.AutoAttach(busid)
        _attach.start()


def release() -> None:
    global _attach
    if _attach is not None:
        _attach.stop()
        _attach = None


def wait_for_iphone(timeout: float = 60) -> str:
    return asyncio.run(device.wait_for_device(timeout))


def attached_iphones() -> list:
    """Serials of the iPhones usbmuxd sees over USB."""
    return asyncio.run(device.list_usb_serials())


def device_info(serial=None) -> dict:
    return asyncio.run(device.info(serial))


def user_app_ids(serial=None) -> frozenset:
    return frozenset(asyncio.run(device.user_app_ids(serial)))


def installed_apps() -> list:
    """(display name, bundle ID) pairs for the apps the user installed."""
    return asyncio.run(device.installed_apps())
