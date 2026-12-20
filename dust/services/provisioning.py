"""First-time setup of a phone. erase() wipes it; callers must confirm with the user first.

The steps are separate so the caller can report progress between them.
"""

import asyncio
import time
from pathlib import Path

from ..storage import keystore, state as store
from ..tools import device
from ..tools.device import ActivationLockedError, DeviceError, ForeignSupervisionError


# The phone can appear on USB and drop off again while it finishes erasing.
SUPERVISE_ATTEMPTS = 30  # 10 seconds apart


def erase(serial: str, keep_esim: bool) -> None:
    """ERASES the phone, then waits for it to drop off USB."""
    asyncio.run(device.erase(serial, keep_esim))
    if not asyncio.run(device.wait_for_disconnect(serial, timeout=180)):
        # Never go on to supervise a phone that still has its data.
        raise DeviceError("The phone didn't start erasing. Unlock it, check the cable and try again.")


def wait_for_hello(serial: str) -> None:
    asyncio.run(device.wait_for_device(1200, serial))


def supervise(serial: str) -> str:
    """Activate and supervise the erased phone. Returns a short status note."""
    for attempt in range(SUPERVISE_ATTEMPTS):
        try:
            return asyncio.run(device.activate_and_supervise(keystore.certificate_der(), serial))
        except (ActivationLockedError, ForeignSupervisionError):  # trying again won't help
            raise
        except Exception as e:  # noqa: BLE001 - the phone is often still booting; retry
            if attempt == SUPERVISE_ATTEMPTS - 1:
                raise DeviceError(f"Couldn't supervise the phone: {e}") from e
            time.sleep(10)


def install_lock(serial: str, keybag: Path, profile: bytes) -> None:
    asyncio.run(device.install_profile(keybag, profile, serial))
    if not asyncio.run(device.status(keybag, serial))["profile_installed"]:
        raise DeviceError("The profile didn't show up on the phone after installing.")


def record_setup(state: dict, dev: dict) -> None:
    state["profile_version"] += 1
    state["pending_push"] = False
    state["device"] = {"udid": dev["udid"], "name": dev["name"], "ios": dev["ios"]}
    state["on_phone"] = list(state["blocklist"])
    store.log(state, f"Restrictions set (phone erased and supervised, profile v{state['profile_version']}, "
                     f"{len(state['on_phone'])} blocked)", phone=True)
    store.save(state)


def status_after_restore(serial: str, keybag: Path) -> dict:
    asyncio.run(device.wait_for_device(120, serial))
    return asyncio.run(device.status(keybag, serial))


def reinstall_lock(state: dict, serial: str, keybag: Path, profile: bytes) -> bool:
    """Put the profile back after a restore removed it. Returns whether it took."""
    apps = state["on_phone"]
    state["on_phone"], state["pending_push"] = [], True  # true until the phone says otherwise
    store.save(state)
    asyncio.run(device.install_profile(keybag, profile, serial))
    if not asyncio.run(device.status(keybag, serial))["profile_installed"]:
        return False
    state["on_phone"], state["pending_push"] = apps, False
    store.log(state, "Restrictions reinstalled after phone setup", phone=True)
    store.save(state)
    return True
