"""Pass the iPhone's USB connection from Windows into WSL with usbipd-win.

WSL can run Windows programs directly, so this calls usbipd.exe from Python.
`usbipd bind` needs admin rights once per device; Dust triggers the normal Windows
admin prompt for that. `usbipd attach --auto-attach` then keeps the phone connected
to WSL through every reboot (the erase and the iCloud restore both reboot it).
"""

import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from ..config import APPLE_VID

_DEFAULT_EXE = "/mnt/c/Program Files/usbipd-win/usbipd.exe"
_LINE = re.compile(r"^(\S+)\s+([0-9a-fA-F]{4}:[0-9a-fA-F]{4})\s+(.+?)\s{2,}(\S.*?)\s*$")


@dataclass
class UsbDevice:
    busid: str
    vid_pid: str
    name: str
    state: str  # "Not shared", "Shared", "Attached" (wording from usbipd)

    @property
    def shared(self) -> bool:
        return not self.state.lower().startswith("not shared")

    @property
    def attached(self) -> bool:
        return self.state.lower().startswith("attached")


def is_wsl() -> bool:
    try:
        return "microsoft" in Path("/proc/version").read_text().lower()
    except OSError:
        return False


def usbipd_exe():
    found = shutil.which("usbipd.exe") or shutil.which("usbipd")
    if found:
        return found
    return _DEFAULT_EXE if Path(_DEFAULT_EXE).exists() else None


def _run(args, timeout=30) -> str:
    exe = usbipd_exe()
    if not exe:
        raise FileNotFoundError("usbipd-win isn't installed on Windows (winget install usbipd).")
    out = subprocess.run([exe, *args], capture_output=True, timeout=timeout)
    text = (out.stdout or b"").decode("utf-8", errors="replace").replace("\r", "")
    if out.returncode != 0:
        err = (out.stderr or b"").decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"usbipd {' '.join(args)} failed: {err or text.strip()}")
    return text


def parse_list(text: str) -> list:
    """Parse the 'Connected:' table of `usbipd list`."""
    devices, in_connected = [], False
    for line in text.splitlines():
        if line.strip().lower().startswith("connected"):
            in_connected = True
            continue
        if in_connected and (not line.strip() or line.strip().lower().startswith("persisted")):
            break
        if in_connected:
            m = _LINE.match(line.strip())
            if m and m.group(1).upper() != "BUSID":
                devices.append(UsbDevice(*m.groups()))
    return devices


def list_apple() -> list:
    return [d for d in parse_list(_run(["list"])) if d.vid_pid.lower().startswith(APPLE_VID)]


def bind(busid: str, force: bool = False) -> None:
    """Share the device with WSL. Opens a Windows admin (UAC) prompt."""
    exe = usbipd_exe()
    if not exe:
        raise FileNotFoundError("usbipd-win isn't installed on Windows (winget install usbipd).")
    # PowerShell runs on the Windows side, so give it a Windows path, e.g.
    # /mnt/c/Program Files/usbipd-win/usbipd.exe -> C:\Program Files\usbipd-win\usbipd.exe
    win_exe = subprocess.run(["wslpath", "-w", exe], capture_output=True, text=True).stdout.strip()
    args = f"bind --busid {busid}" + (" --force" if force else "")
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command",
         f"Start-Process -FilePath '{win_exe}' -ArgumentList '{args}' -Verb RunAs -Wait -WindowStyle Hidden"],
        timeout=300,
    )


class AutoAttach:
    """Keeps `usbipd attach --wsl --auto-attach` running in the background."""

    def __init__(self, busid: str):
        self.busid = busid
        self.proc = None

    def start(self) -> None:
        exe = usbipd_exe()
        if not exe:
            raise FileNotFoundError("usbipd-win isn't installed on Windows (winget install usbipd).")
        self.proc = subprocess.Popen(
            [exe, "attach", "--wsl", "--busid", self.busid, "--auto-attach"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
        )

    def running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def stop(self) -> None:
        if self.running():
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None
