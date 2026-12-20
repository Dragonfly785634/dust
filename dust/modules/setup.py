"""Set Restrictions: from the block list to a locked iPhone. ERASES the phone unless it's already set up."""

from pathlib import Path

from .. import ui
from ..config import KEY_FILE
from ..services import connection, provisioning, restrictions
from ..services.connection import DeviceError
from ..storage import keystore, state as store
from .applications import show_block_list
from .connection import is_connected
from .restrictions import push_block_list
from .security import unlock_key

BEFORE_ERASE = [
    "Everything I want back has finished syncing to iCloud, or is saved somewhere else",
    "The iCloud backup is finished (Settings › your name › iCloud › iCloud Backup › Back Up Now)",
    "Find My is off (Settings › your name › Find My)",
]


def set_restrictions() -> None:
    try:
        _set_restrictions()
    except DeviceError as e:  # anything that goes wrong from the erase on is handled further down
        ui.error(str(e))
        ui.info("Stopped. Nothing was erased.")


def _set_restrictions() -> None:
    state = store.load()

    ui.header("Set restrictions")
    ui.danger("THIS ERASES YOUR IPHONE. Everything on it is deleted.")
    ui.danger("You can't restore an iCloud backup made before this: it removes the restrictions again.")
    ui.danger("Only what syncs with iCloud comes back. Data kept only inside apps is lost.")
    ui.danger("Afterwards, apps can only be unblocked from this computer with your key and password,")
    ui.danger("or by erasing the iPhone again.")

    show_block_list(state["blocklist"])
    if not state["blocklist"]:
        ui.info("Add apps first with Add Apps to Block List.")
        return
    if not ui.confirm("Do you want to proceed?", default=False):
        return

    ui.header("1 · Connect the iPhone")
    if not is_connected():
        return
    phones = connection.attached_iphones()
    if len(phones) != 1:
        ui.error("Unplug every iPhone except the one to restrict." if phones else "No iPhone found.")
        return
    serial = phones[0]  # every step below uses this phone and no other
    ui.info("Unlock the iPhone and tap 'Trust' if it asks.")
    dev = connection.device_info(serial)
    ui.ok(f"{dev['name']} · iOS {dev['ios']}")
    major = int(str(dev["ios"]).split(".")[0] or 0)
    if major and major < 15:
        ui.error("Dust needs iOS 15 or newer.")
        return
    if major >= 27:
        ui.warn("iOS 27+: Apple deprecated the app-block key Dust uses, so blocking may not work on this phone.")

    ui.header("2 · Restrictions on the iPhone now")
    if not _continue_to_erase(state, dev, serial):
        return

    ui.header("3 · Save your data")
    ui.info("In Settings › your name › iCloud, turn on everything you want back, e.g. Photos, Contacts, Messages.")
    ui.info("Check apps that keep their own data, e.g. authenticator codes and WhatsApp chats.")
    ui.info("The backup is your way back if you change your mind. Restoring it removes the restrictions.")
    while len(ui.checkbox("Tick each one when it's done (space ticks):", BEFORE_ERASE)) < len(BEFORE_ERASE):
        if ui.select("All are needed before erasing.", ["Check again", "Stop"]) == "Stop":
            ui.info("Stopped. Nothing was erased.")
            return
    keep_esim = ui.confirm("Keep the eSIM on the iPhone, if it has one?")

    ui.header("4 · Your key")
    if keystore.exists():
        password = unlock_key()
    else:
        ui.info("Dust makes a key for this iPhone. You need it and its password to unblock apps.")
        password = ui.new_password()
        keystore.create(password)
        ui.ok(f"Key saved to {KEY_FILE}")

    ui.header("5 · Erase and lock")
    ui.danger(f"Last chance: this erases {dev['name']}.")
    if ui.text("Type ERASE to continue:") != "ERASE":
        ui.info("Stopped. Nothing was erased.")
        return
    profile = restrictions.build(state, state["blocklist"])
    with keystore.unlocked(password) as keybag:
        try:
            _erase_and_lock(serial, keep_esim, keybag, profile)
        except DeviceError as e:
            ui.error(str(e))
            ui.info("This didn't finish. Choose Set Restrictions again to pick up from here.")
            return
        provisioning.record_setup(state, dev)

        ui.header("6 · Set up the iPhone")
        ui.info("Now go through the startup screens on the iPhone. Every choice there is yours.")
        ui.danger("On the transfer screen, don't restore a backup or copy from another iPhone: it removes the restrictions.")
        ui.info("Set it up without transferring, then sign in to iCloud. Your synced data comes back by itself.")
        ui.info("Keep the cable plugged in.")
        ui.pause("Press any key once the iPhone is at its Home Screen")

        ui.header("7 · Final check")
        locked = _recheck(serial, keybag, profile, state)

    if locked:
        ui.ok("The iPhone is locked. Try opening a blocked app to see it for yourself.")
    else:
        ui.warn("Dust couldn't confirm that the restrictions are on the iPhone.")


def _continue_to_erase(state: dict, dev: dict, serial: str) -> bool:
    """Look at what's on the phone. False if there's nothing left to do, or the user stops."""
    phone = restrictions.phone_status(serial)
    if not phone["supervised"]:
        ui.info("None. Dust isn't set up on this iPhone.")
        return True
    if not restrictions.is_managed_by_dust(phone):
        ui.error(f"This iPhone is managed by {phone['organization'] or 'someone else'}, so Dust can't restrict it.")
        return False

    ui.ok("Dust is already set up on this iPhone" + ("." if phone["profile_installed"] else ", but nothing is blocked."))
    send, erase = "Send the block list (doesn't erase)", "Erase the iPhone and start over"
    if not keystore.exists():
        ui.warn("Its key isn't on this computer. If you have a copy, stop and use Load Key Info.")
    choice = ui.select("What do you want to do?", [send, erase, "Stop"] if keystore.exists() else [erase, "Stop"])
    if choice == send:
        state["device"] = {"udid": serial, "name": dev["name"], "ios": dev["ios"]}
        push_block_list(state)
    return choice == erase


def _erase_and_lock(serial: str, keep_esim: bool, keybag: Path, profile: bytes) -> None:
    ui.warn("Don't touch the iPhone or the cable until Dust says so.")
    ui.info("Erasing… the iPhone restarts several times; this takes a few minutes.")
    provisioning.erase(serial, keep_esim)
    ui.info("Waiting for the iPhone to reach the Hello screen (up to 20 minutes)…")
    provisioning.wait_for_hello(serial)
    ui.ok("The iPhone is back.")

    ui.info("Activating and supervising…")
    ui.ok(f"iPhone {provisioning.supervise(serial)}.")

    ui.info("Installing the restrictions…")
    provisioning.install_lock(serial, keybag, profile)
    ui.ok("Restrictions installed.")


def _recheck(serial: str, keybag: Path, profile: bytes, state: dict) -> bool:
    """Whether the lock is still on the phone after the startup screens."""
    try:
        s = provisioning.status_after_restore(serial, keybag)
    except Exception as e:  # noqa: BLE001
        ui.warn(f"Couldn't check the phone ({e}). Use View Current Restrictions later.")
        return False
    if not s["supervised"]:
        restrictions.record_lost(state, s)
        ui.error("The restrictions are gone. This happens when a backup is restored or data is copied to the phone.")
        return False
    if s["profile_installed"]:
        ui.ok("Restrictions are still installed.")
        return True
    ui.warn("The restrictions were removed. Reinstalling…")
    try:
        reinstalled = provisioning.reinstall_lock(state, serial, keybag, profile)
    except DeviceError as e:
        ui.error(str(e))
        reinstalled = False
    if reinstalled:
        ui.ok("Profile reinstalled.")
    else:
        ui.error("Reinstall failed, so nothing is blocked yet. Use Update Restrictions to send the block list again.")
    return reinstalled
