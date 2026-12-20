"""Connecting the iPhone over USB."""

from .. import ui
from ..services import connection
from ..services.connection import DeviceError


def is_connected() -> bool:
    """connect_usb(), but False when there's no phone or the user stops, instead of closing Dust."""
    try:
        connect_usb()
        return True
    except ui.End_Program:
        return False


def connect_usb() -> None:
    """Step 1: find the iPhone on Windows and keep it attached to WSL."""
    if not connection.needs_usbipd():
        ui.info("Not running in WSL, so skipping usbipd. Make sure usbmuxd can see the phone.")
        return
    if not connection.usbipd_installed():
        ui.error("usbipd-win isn't installed. In PowerShell run:  winget install usbipd")
        raise ui.End_Program()

    while True:
        try:
            devices = connection.find_iphones()
        except Exception as e:  # noqa: BLE001 - show any usbipd failure plainly
            ui.error(str(e))
            raise ui.End_Program()
        if devices:
            break
        ui.warn("No iPhone found on Windows. Plug it in with a cable and unlock it.")
        if not ui.confirm("Look again?"):
            raise ui.End_Program()

    dev = devices[0]
    if len(devices) > 1:
        dev = ui.select("Which device?", [ui.Choice(f"{d.name} ({d.busid})", d) for d in devices])
    ui.ok(f"Found {dev.name} on USB bus {dev.busid}")

    if not dev.shared:
        ui.info("Windows needs to share this USB device with WSL once. Click Yes on the admin prompt.")
        connection.share(dev)
        dev = connection.refresh(dev)
        if not dev.shared:
            ui.warn("It still isn't shared. If iTunes or the Apple Devices app is open, close it.")
            if ui.confirm("Try again with --force (takes the device away from Windows apps)?"):
                connection.share(dev, force=True)
            dev = connection.refresh(dev)
            if not dev.shared:
                ui.error("Couldn't share the iPhone with WSL.")
                raise ui.End_Program()

    connection.attach(dev.busid)
    ui.info("Attaching to WSL (it stays attached through reboots while Dust runs)…")
    try:
        serial = connection.wait_for_iphone()
    except DeviceError as e:
        ui.error(str(e))
        raise ui.End_Program()
    ui.ok(f"iPhone visible in WSL ({serial[:8]}…)")
