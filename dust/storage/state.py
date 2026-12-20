"""Dust's saved state (dust.json): block list, device, profile version, activity log."""

import json
from datetime import datetime

from ..config import DUST_FILE, ensure_dirs

DEFAULT = {
    "device": None,  # {"udid", "name", "ios"}
    "profile_uuid": None,
    "profile_version": 0,
    "blocklist": [],  # [{"name", "bundle_id", "domains"}], see core/blocklist.py
    "on_phone": [],  # the block list as last confirmed on the phone (it can't list this itself)
    "pending_push": False,  # the block list changed since it was last put on the phone
    "log": [],  # [{"when", "what", "phone"}], newest first; phone: it changed the iPhone
}


def load() -> dict:
    if not DUST_FILE.exists():
        return json.loads(json.dumps(DEFAULT))

    data = json.loads(DUST_FILE.read_text())

    for k, v in DEFAULT.items():
        data.setdefault(k, json.loads(json.dumps(v)))

    return data


def save(state: dict) -> None:
    ensure_dirs()
    tmp = DUST_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2))
    tmp.chmod(0o600)
    tmp.replace(DUST_FILE)


def log(state: dict, what: str, phone: bool = False) -> None:
    """Add to the activity log. Pass phone=True for anything that changed the iPhone."""
    state["log"].insert(0, {"when": datetime.now().strftime("%Y-%m-%d %H:%M"), "what": what, "phone": phone})
    del state["log"][200:]


def last_phone_change(state: dict):
    """The newest log entry that changed the iPhone, or None."""
    return next((e for e in state["log"] if e.get("phone")), None)
