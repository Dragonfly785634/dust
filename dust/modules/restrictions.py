"""Changing which apps are restricted."""

from pathlib import Path

from .. import ui
from ..services import restrictions
from ..services.connection import DeviceError
from ..storage import keystore, state as store
from .applications import choose_apps, pick_from_phone, show_block_list, show_entries, summary
from .connection import is_connected
from .security import unlock_key


def append_block_list() -> None:
    """Add Apps to Block List UI Module"""
    ui.header("Add apps to the block list")
    picked = pick_from_phone(store.load()["blocklist"])
    if picked:
        added = restrictions.add_to_block_list(picked)
        next_step = "Update Restrictions" if store.load()["device"] else "Set Restrictions"
        ui.ok(f"Added {added} app{'s' if added != 1 else ''}. Not on the phone yet. Use {next_step}.")
    else:
        ui.info("Nothing added.")
    show_block_list(store.load()["blocklist"])


def view_restrictions() -> None:
    """Whether Dust is set up on the phone, the block list, what's blocked there, and the last change."""
    state = store.load()
    phone = _check_phone(state)
    set_up = phone is not None and restrictions.is_set_up(phone)
    if phone is not None:
        restrictions.record_lost(state, phone)

    ui.header("Current restrictions")
    if phone is None:
        ui.warn("Dust set up on phone: couldn't check")
    elif set_up:
        ui.ok("Dust set up on phone")
    else:
        ui.error("Dust set up on phone")

    show_block_list(state["blocklist"])
    if state["pending_push"]:
        ui.warn("The block list has changes that aren't on the phone yet.")

    # The phone only reports that the profile is there, so the list is what Dust last sent.
    if phone is not None and not set_up:
        blocked, empty = [], "None. Dust isn't active on this phone."
    elif set_up and not state["device"]:
        blocked, empty = [], "Unknown. Dust was set up from another computer."
    else:
        blocked, empty = state["on_phone"], "None."
    show_entries("Apps blocked on phone:" if phone else "Apps blocked on phone (last known):", blocked, empty)

    ui.header("Last change to phone:")
    change = store.last_phone_change(state)
    ui.info(f"{change['when']}  {change['what']}" if change else "Dust hasn't changed the phone yet.")


def _check_phone(state: dict):
    """The phone's status, or None if it can't be reached."""
    if not is_connected():
        return None
    ui.info("Checking the iPhone. Unlock it and tap 'Trust' if it asks.")
    try:
        return restrictions.phone_status((state["device"] or {}).get("udid"))
    except DeviceError as e:
        ui.error(str(e))
        return None


def update_restrictions() -> None:
    """Block or unblock apps on a phone that's already set up. Needs the key and its password."""
    state = store.load()
    ui.header("Change blocked apps")
    if _ready_to_push(state):
        summary(state["blocklist"])
        summary(choose_apps(state))
        store.save(state)  # keep the choices even if the push is cancelled or fails
        push_block_list(state)


def _ready_to_push(state: dict) -> bool:
    if not keystore.exists():
        ui.error("No supervision key on this computer. Use Set Restrictions, or load a key backup.")
    elif not state["device"]:
        ui.error("No iPhone has been set up from this computer. Use Set Restrictions first.")
    else:
        return True
    return False


def push_block_list(state: dict) -> None:
    """Send the saved block list to the phone in state, after asking."""
    apps = state["blocklist"]
    if not apps:
        ui.warn("The block list is empty, so this unblocks every app.")
    if not ui.confirm("Push this to the iPhone?", default=bool(apps)):
        ui.info("Nothing was sent to the phone.")
        return
    pw = unlock_key()
    if not is_connected():
        ui.info("Nothing was sent to the phone.")
        return
    ui.info("Updating the iPhone. Keep it unlocked…")
    try:
        restrictions.push(state, apps, pw)
    except DeviceError as e:
        ui.error(str(e))
        return
    ui.ok(f"dust-lock v{state['profile_version']} is on the phone.")


def build_only(out: Path) -> None:
    state = store.load()
    apps = state["blocklist"]
    restrictions.write_profile(state, apps, out)
    summary(apps)
    ui.ok(f"Wrote {out} (not installed anywhere)")
