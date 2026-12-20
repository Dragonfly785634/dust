"""Build the dust-lock profile, put it on the phone and check that it's there."""

import asyncio
from pathlib import Path

from ..config import PROGRAM_NAME
from ..core import blocklist
from ..core.profile import build_profile, new_profile_uuid
from ..storage import keystore, state as store
from ..tools import device
from ..tools.device import DeviceError


def add_to_block_list(apps) -> int:
    """Save block list entries to dust.json. Returns how many were new. Doesn't touch the phone."""
    state = store.load()
    new = blocklist.not_listed(state["blocklist"], apps)
    if new:
        set_block_list(state, blocklist.merge(state["blocklist"], new))
        store.save(state)
    return len(new)


def set_block_list(state: dict, entries) -> None:
    """Replace the block list and log what was added and removed. The caller saves the state."""
    old = state["blocklist"]
    added, removed = blocklist.not_listed(old, entries), blocklist.not_listed(entries, old)
    if not added and not removed:
        return
    state["blocklist"] = list(entries)
    state["pending_push"] = True
    if added:
        store.log(state, f"Added to block list: {_names(added)}")
    if removed:
        store.log(state, f"Removed from block list: {_names(removed)}")


def _names(entries, limit: int = 10) -> str:
    names = ", ".join(e["name"] for e in entries[:limit])
    return names + (f" and {len(entries) - limit} more" if len(entries) > limit else "")


def build(state: dict, apps) -> bytes:
    bundles, domains = blocklist.collect(apps)
    if not state["profile_uuid"]:
        state["profile_uuid"] = new_profile_uuid()
    return build_profile(bundles, domains, state["profile_version"] + 1, state["profile_uuid"])


def write_profile(state: dict, apps, out: Path) -> None:
    """Save the profile to a file without installing it."""
    profile = build(state, apps)
    store.save(state)
    Path(out).write_bytes(profile)


def push(state: dict, apps, password: str) -> None:
    """Install an updated profile, then record it. Raises DeviceError if it didn't take."""
    profile = build(state, apps)
    serial = (state["device"] or {}).get("udid")
    with keystore.unlocked(password) as keybag:
        asyncio.run(device.install_profile(keybag, profile, serial))
        ok = asyncio.run(device.status(keybag, serial))["profile_installed"]
    if not ok:
        raise DeviceError("The phone didn't report the updated profile.")
    state["profile_version"] += 1
    state["pending_push"] = False
    state["on_phone"] = list(apps)
    store.log(state, f"Restrictions updated (profile v{state['profile_version']}, {len(apps)} blocked)", phone=True)
    store.save(state)


def is_set_up(status: dict) -> bool:
    """Whether a phone_status() shows a phone supervised by Dust with the Dust profile on it."""
    return is_managed_by_dust(status) and status["profile_installed"]


def is_managed_by_dust(status: dict) -> bool:
    """Supervised by Dust, whether or not the Dust profile is on it."""
    return status["supervised"] and status["organization"] == PROGRAM_NAME


def record_lost(state: dict, status: dict) -> None:
    """Correct the saved record when the phone turns out not to have the restrictions Dust put on it."""
    if not state["on_phone"] or is_set_up(status):
        return
    state["on_phone"], state["pending_push"] = [], True
    if not is_managed_by_dust(status):
        state["device"] = None  # it has to go through Set Restrictions again
    store.log(state, "Restrictions found missing from the phone (an erase or a backup restore removes them)", phone=True)
    store.save(state)


def phone_status(serial=None, password=None) -> dict:
    """Supervision and profile state. Connects with the key if a password is given."""
    if password is None:
        return asyncio.run(device.status(None, serial))
    with keystore.unlocked(password) as keybag:
        return asyncio.run(device.status(keybag, serial))
