"""Everything that talks to the iPhone, via pymobiledevice3 (async)."""

import asyncio
import functools
import os
import time
import uuid
from pathlib import Path

from pymobiledevice3 import usbmux
from pymobiledevice3.exceptions import (
    CloudConfigurationAlreadyPresentError,
    ConnectionFailedToUsbmuxdError,
    DeviceNotFoundError,
    MobileActivationException,
    NoDeviceConnectedError,
    PyMobileDevice3Exception,
)
from pymobiledevice3.lockdown import create_using_usbmux
from pymobiledevice3.services.installation_proxy import InstallationProxyService
from pymobiledevice3.services.mobile_activation import MobileActivationService
from pymobiledevice3.services.mobile_config import MobileConfigService

from ..config import PROGRAM_NAME, PAIR_DIR, PROFILE_ID, ensure_dirs
from .usb import is_wsl

if is_wsl():
    # In WSL, pymobiledevice3 defaults to iTunes on Windows (127.0.0.1:27015).
    # Dust passes the phone into WSL with usbipd, so use the usbmuxd running here.
    os.environ.setdefault("USBMUXD_SOCKET_ADDRESS", "/var/run/usbmuxd")


class DeviceError(Exception):
    pass


class ForeignSupervisionError(DeviceError):
    """The phone already carries someone else's supervision settings."""


class ActivationLockedError(DeviceError):
    """Find My was still on when the phone was erased."""


def _failing_to(action: str):
    """Turn anything the library raises into a DeviceError, so callers have one error to handle."""
    def decorate(f):
        @functools.wraps(f)
        async def wrapper(*args, **kwargs):
            try:
                return await f(*args, **kwargs)
            except (PyMobileDevice3Exception, OSError, EOFError) as e:
                # Many of these exceptions carry no message, so include the type.
                raise DeviceError(f"Couldn't {action}: {e!r}") from e
        return wrapper
    return decorate


# ---------------------------------------------------------------- finding the phone

async def list_usb_serials() -> list:
    try:
        devices = await usbmux.list_devices()
    except (ConnectionFailedToUsbmuxdError, ConnectionRefusedError, FileNotFoundError) as e:
        raise DeviceError(
            "usbmuxd isn't running in WSL. Start it with:  sudo usbmuxd -f &   "
            "(or  sudo systemctl start usbmuxd)"
        ) from e
    return [d.serial for d in devices if d.connection_type == "USB"]


async def wait_for_device(timeout: float, serial=None) -> str:
    """Wait until an iPhone (or a specific one) shows up over USB. Returns its serial."""
    deadline = time.monotonic() + timeout
    last_error = None
    while time.monotonic() < deadline:
        try:
            serials = await list_usb_serials()
            last_error = None
        except DeviceError as e:
            # Keep trying: usbmuxd can restart while the phone reboots.
            serials = []
            last_error = e
        if serial and serial in serials:
            return serial
        if not serial and serials:
            return serials[0]
        await asyncio.sleep(2)
    if last_error is not None:
        reason = f"{last_error} [{last_error.__cause__!r}]" if last_error.__cause__ else str(last_error)
        raise DeviceError(f"Timed out waiting for the iPhone to connect. {reason}") from last_error
    raise DeviceError("Timed out waiting for the iPhone to connect. usbmuxd is running but sees no iPhone.")


async def wait_for_disconnect(serial: str, timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if serial not in await list_usb_serials():
                return True
        except DeviceError:
            return True
        await asyncio.sleep(2)
    return False


async def connect(serial=None, autopair=True):
    """Open a lockdown connection. With autopair, the phone shows 'Trust This Computer?'."""
    ensure_dirs()
    try:
        return await create_using_usbmux(
            serial=serial, autopair=autopair, pair_timeout=180, pairing_records_cache_folder=PAIR_DIR
        )
    except (NoDeviceConnectedError, DeviceNotFoundError) as e:
        raise DeviceError("No iPhone found. Check the cable and that it's attached to WSL.") from e
    except ConnectionFailedToUsbmuxdError as e:
        raise DeviceError("usbmuxd isn't running in WSL. Start it with:  sudo usbmuxd -f &") from e


async def connect_supervised(keybag: Path, serial=None):
    """Connect as the supervision host, pairing with the key if needed (no Trust prompt)."""
    ld = await connect(serial, autopair=False)
    if getattr(ld, "paired", False):
        return ld
    await ld.pair_supervised(keybag, timeout=120)
    await ld.close()
    ld = await connect(serial, autopair=False)
    if not getattr(ld, "paired", False):
        await ld.close()
        raise DeviceError("Supervised pairing failed. Is this the right key for this phone?")
    return ld


# ---------------------------------------------------------------- reading info

@_failing_to("read the iPhone's details")
async def info(serial=None) -> dict:
    async with await connect(serial) as ld:
        v = ld.all_values
        return {
            "udid": ld.identifier,
            "name": v.get("DeviceName", "iPhone"),
            "ios": ld.product_version,
            "model": v.get("ProductType", ""),
            "activation": v.get("ActivationState", ""),
        }


@_failing_to("read the apps")
async def user_app_ids(serial=None) -> set:
    async with await connect(serial) as ld:
        async with InstallationProxyService(lockdown=ld) as ip:
            apps = await ip.get_apps(application_type="User")
    return set(apps.keys())


@_failing_to("read the apps")
async def installed_apps(serial=None) -> list:
    """The apps the user installed, as (display name, bundle ID) pairs sorted by name."""
    async with await connect(serial) as ld:
        async with InstallationProxyService(lockdown=ld) as ip:
            apps = await ip.get_apps(application_type="User")

    named = [
        (details.get("CFBundleDisplayName") or details.get("CFBundleName") or bundle_id, bundle_id)
        for bundle_id, details in apps.items()
    ]
    return sorted(named, key=lambda app: (app[0].casefold(), app[1]))


# ---------------------------------------------------------------- erase + supervise

@_failing_to("erase the phone")
async def erase(serial: str, keep_esim: bool) -> None:
    async with await connect(serial) as ld:
        async with MobileConfigService(lockdown=ld) as mc:
            await mc.erase_device(preserve_data_plan=keep_esim, disallow_proximity_setup=False)


def cloud_configuration(cert_der: bytes) -> dict:
    """Supervision settings for Setup Assistant. Like pymobiledevice3's supervise(),
    but without SkipSetup, so the user still gets every setup screen."""
    return {
        "AllowPairing": True,
        "CloudConfigurationUIComplete": True,
        "ConfigurationSource": 2,
        "ConfigurationWasApplied": True,
        "IsMDMUnremovable": False,
        "IsMandatory": True,
        "IsMultiUser": False,
        "IsSupervised": True,
        "OrganizationMagic": str(uuid.uuid4()),
        "OrganizationName": PROGRAM_NAME,
        "PostSetupProfileWasInstalled": True,
        "SupervisorHostCertificates": [cert_der],
    }


@_failing_to("supervise the phone")
async def activate_and_supervise(cert_der: bytes, serial=None) -> str:
    """Run on the freshly erased phone (Hello screen). Returns a short status note."""
    async with await connect(serial) as ld:  # a phone in setup pairs without a Trust prompt
        activation = MobileActivationService(ld)
        if await activation.state() == "Unactivated":
            try:
                await activation.activate(skip_apple_id_query=True)
            except MobileActivationException as e:
                if "iCloud locked" not in str(e):
                    raise
                raise ActivationLockedError(
                    "Activation Lock is on, because Find My wasn't turned off. Set the phone up with your "
                    "Apple Account, turn off Find My, then run Set Restrictions again."
                ) from e
        async with MobileConfigService(lockdown=ld) as mc:
            try:
                await mc.set_cloud_configuration(cloud_configuration(cert_der))
                return "supervised"
            except CloudConfigurationAlreadyPresentError:
                current = await mc.get_cloud_configuration() or {}
                if current.get("IsSupervised") and current.get("OrganizationName") == PROGRAM_NAME:
                    return "already supervised by Dust"
                raise ForeignSupervisionError(
                    "This phone already has supervision settings from someone else. "
                    "Erase it again and rerun setup."
                )


# ---------------------------------------------------------------- profile

@_failing_to("install the profile")
async def install_profile(keybag: Path, profile: bytes, serial=None) -> None:
    async with await connect_supervised(keybag, serial) as ld:
        async with MobileConfigService(lockdown=ld) as mc:
            await mc.install_profile_silent(keybag, profile)


@_failing_to("read the phone's status")
async def status(keybag=None, serial=None) -> dict:
    """Supervision and profile state. Uses the key to connect if one is unlocked."""
    ld = await (connect_supervised(keybag, serial) if keybag else connect(serial))
    async with ld:
        async with MobileConfigService(lockdown=ld) as mc:
            cloud = await mc.get_cloud_configuration() or {}
            profiles = (await mc.get_profile_list() or {}).get("ProfileMetadata", {}) or {}
        return {
            "name": ld.all_values.get("DeviceName", "iPhone"),
            "ios": ld.product_version,
            "supervised": bool(cloud.get("IsSupervised")),
            "organization": cloud.get("OrganizationName"),
            "profile_installed": PROFILE_ID in profiles,
            "profile_meta": profiles.get(PROFILE_ID, {}),
        }
