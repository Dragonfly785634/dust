"""
Define filesystem locations and identifiers used by the Dust program.
"""

import os
from pathlib import Path

# Where Dust keeps its data: .dust/ next to the code (in the repository root), no matter
# which folder Dust is started from. Set DUST_HOME to use another folder.
# It holds the supervision key, so it must stay in .gitignore.
WORKING_DIRECTORY = Path(os.environ.get("DUST_HOME", str(Path(__file__).resolve().parent.parent / ".dust")))

# pymobiledevice3 pair records for the phone (one .plist per device).
PAIR_DIR = WORKING_DIRECTORY / "pair_records"

# Supervision identity: private key (password-encrypted PEM) + certificate (PEM).
KEY_FILE = WORKING_DIRECTORY / "supervision.pem.enc"

# Blocklist, device info, profile version, activity log.
DUST_FILE = WORKING_DIRECTORY / "dust.json"

# Apple's USB vendor ID, used to spot the iPhone in `usbipd list`.
APPLE_VID = "05ac"

PROGRAM_NAME = "Dust"

# Fixed identifier, so every update replaces the same profile instead of adding another.
PROFILE_ID = "com.dust.lock"


def ensure_dirs() -> None:
    # Sets permissions as well so only this user account can edit the folders
    WORKING_DIRECTORY.mkdir(mode=0o700, parents=True, exist_ok=True)
    PAIR_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
