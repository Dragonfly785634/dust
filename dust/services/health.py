"""Checks whether this computer is ready to work with an iPhone. Changes nothing."""

import asyncio
import os
import platform
from importlib.metadata import PackageNotFoundError, version

from ..config import KEY_FILE, WORKING_DIRECTORY
from ..storage import keystore, state as store
from ..tools import device, usb

OK, NOTE, PROBLEM = "ok", "note", "problem"


def run_checks() -> list:
    """(result, message) pairs. A NOTE is normal at some stages, e.g. no phone plugged in."""
    return [check() for check in (_software, _usbipd, _iphone_on_windows, _iphone_in_wsl, _data_folder,
                                  _saved_data, _key, _setup)]


def _software():
    try:
        return OK, f"Python {platform.python_version()}, pymobiledevice3 {version('pymobiledevice3')}"
    except PackageNotFoundError:
        return PROBLEM, "pymobiledevice3 isn't installed. Run: pip install -r requirements.txt"


def _usbipd():
    if not usb.is_wsl():
        return NOTE, "Not running in WSL, so usbipd isn't needed"
    if usb.usbipd_exe():
        return OK, "usbipd-win is installed"
    return PROBLEM, "usbipd-win isn't installed. In PowerShell run: winget install usbipd"


def _iphone_on_windows():
    if not usb.is_wsl() or not usb.usbipd_exe():
        return NOTE, "Windows USB not checked"
    try:
        phones = usb.list_apple()
    except Exception as e:  # noqa: BLE001 - show any usbipd failure plainly
        return PROBLEM, f"Couldn't list USB devices: {e}"
    if not phones:
        return NOTE, "No iPhone plugged into Windows"
    return OK, "Windows sees: " + ", ".join(f"{p.name} ({p.state})" for p in phones)


def _iphone_in_wsl():
    try:
        count = len(asyncio.run(device.list_usb_serials()))
    except device.DeviceError as e:
        # usbmuxd is often started only when a phone is attached, so this alone isn't a fault.
        return NOTE, str(e)
    return (OK, f"usbmuxd is running and sees {count} iPhone(s)") if count else (
        NOTE, "usbmuxd is running but sees no iPhone. Use Connect iphone VIA USB")


def _data_folder():
    if not WORKING_DIRECTORY.exists():
        return NOTE, f"No data folder yet ({WORKING_DIRECTORY})"
    if not os.access(WORKING_DIRECTORY, os.R_OK | os.W_OK | os.X_OK):
        return PROBLEM, f"Can't write to the data folder {WORKING_DIRECTORY}"
    if WORKING_DIRECTORY.stat().st_mode & 0o077:
        return PROBLEM, f"Other users can open the data folder. Run: chmod 700 '{WORKING_DIRECTORY}'"
    return OK, f"Data folder is private and writable ({WORKING_DIRECTORY})"


def _saved_data():
    try:
        state = store.load()
    except (OSError, ValueError) as e:
        return PROBLEM, f"dust.json can't be read: {e}"
    count = len(state["blocklist"])
    return OK, f"Saved data is readable, {count} on the block list"


def _key():
    if not keystore.exists():
        return NOTE, "No supervision key yet. Set Restrictions creates it"
    try:
        keystore.certificate_der()
    except (OSError, ValueError) as e:
        return PROBLEM, f"The supervision key {KEY_FILE} is damaged: {e}"
    return OK, "Supervision key is present"


def _setup():
    try:
        state = store.load()
    except (OSError, ValueError):
        return NOTE, "Setup not checked"
    if not state["device"]:
        return NOTE, "No iPhone has been set up from this computer"
    if not keystore.exists():
        return PROBLEM, f"{state['device']['name']} is set up, but its supervision key is missing. Load a key backup"
    if state["pending_push"]:
        return NOTE, f"{state['device']['name']} is set up, but the latest block list isn't on it yet"
    return OK, f"{state['device']['name']} is set up and has the latest block list"
