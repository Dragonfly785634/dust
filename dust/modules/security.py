"""The supervision key: password prompt, backup and restore."""

import re
from pathlib import Path

from .. import ui
from ..storage import keystore


def unlock_key() -> str:
    """Ask for the key password until it works. Returns the password."""
    for _ in range(5):
        pw = ui.password("Supervision key password:")
        if keystore.check_password(pw):
            return pw
        ui.warn("Wrong password.")
    ui.error("Too many wrong attempts.")
    raise ui.End_Program()


def export_key() -> None:
    ui.header("Back up the supervision key")
    if not keystore.exists():
        ui.error("No key on this computer yet. Set Restrictions creates it.")
        return
    ui.info("The key in the backup stays encrypted with your key password. The pairing records don't,")
    ui.info("so keep the file private. Store it off this PC, e.g. on a USB stick or in your password manager.")
    dest = _to_path(ui.text("Save backup to (folder or .zip path):", default=str(Path.home())))
    try:
        path = keystore.export_bundle(dest)
    except FileExistsError:
        ui.error("That file already exists. Nothing was saved.")
        return
    except (OSError, ValueError) as e:
        ui.error(f"Couldn't save the backup: {e}")
        return
    ui.ok(f"Saved {path}")


def import_key() -> None:
    ui.header("Restore a key backup")
    src = _to_path(ui.text("Path to the dust-key-backup .zip:"))
    if not src.is_file():
        ui.error("File not found.")
        return
    try:
        keystore.read_bundle(src)
        if not _unlocks(src):
            ui.error("Too many wrong attempts. Nothing was changed.")
            return
        ui.warn("This replaces the block list, log and phone details on this computer with the backup's"
                + (", and the current key too." if keystore.exists() else "."))
        if not ui.confirm("Replace them?", default=False):
            ui.info("Nothing was changed.")
            return
        replaced = keystore.import_bundle(src, overwrite=True)
    except (OSError, ValueError) as e:
        ui.error(f"Couldn't restore the backup: {e}")
        return
    ui.ok("Key restored. This computer can now change the lock.")
    if replaced:
        ui.info(f"What it replaced was saved to {replaced}")


def _unlocks(src: Path) -> bool:
    for _ in range(5):
        if keystore.bundle_unlocks(src, ui.password("Password of the key in the backup:")):
            return True
        ui.warn("Wrong password.")
    return False


def _to_path(text: str) -> Path:
    """A typed path: allows ~, quotes and Windows paths (C:\\Users\\me is /mnt/c/Users/me in WSL)."""
    text = text.strip().strip("\"'")
    drive = re.match(r"([A-Za-z]):[\\/]*", text)
    if drive:
        text = f"/mnt/{drive[1].lower()}/" + text[drive.end():].replace("\\", "/")
    return Path(text).expanduser()
