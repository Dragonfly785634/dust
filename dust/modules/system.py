"""Status and activity history."""

from .. import ui
from ..services import health, restrictions
from ..services.connection import DeviceError
from ..storage import keystore, state as store
from .applications import summary
from .connection import connect_usb
from .security import unlock_key


def status() -> None:
    state = store.load()
    ui.header("Status")
    apps = state["blocklist"]
    if state["device"]:
        ui.info(f"Set up: {state['device']['name']} · profile v{state['profile_version']}")
    summary(apps)
    ui.info(f"Key: {'present (encrypted)' if keystore.exists() else 'missing'}")
    if not ui.confirm("Check the connected iPhone too?"):
        _print_log(state)
        return
    connect_usb()
    serial = (state["device"] or {}).get("udid")
    try:
        password = unlock_key() if keystore.exists() else None
        s = restrictions.phone_status(serial, password)
    except DeviceError as e:
        ui.error(str(e))
        return
    ui.info(f"Phone: {s['name']} · iOS {s['ios']}")
    (ui.ok if s["supervised"] else ui.warn)(
        f"Supervised: {'yes, by ' + str(s['organization']) if s['supervised'] else 'no'}")
    (ui.ok if s["profile_installed"] else ui.warn)(
        f"dust-lock profile: {'installed' if s['profile_installed'] else 'NOT installed'}")
    _print_log(state)


def app_health() -> None:
    """Check that this computer is ready to work with an iPhone."""
    ui.header("App health:")
    show = {health.OK: ui.ok, health.NOTE: ui.info, health.PROBLEM: ui.error}
    results = health.run_checks()
    for result, message in results:
        show[result](message if result != health.NOTE else f"- {message}")
    problems = sum(result == health.PROBLEM for result, _ in results)
    ui.info(f"{problems} problem(s) found." if problems else "No problems found.")


def view_logs() -> None:
    """The whole activity log, newest last so it ends up right above the menu."""
    log = store.load()["log"]
    ui.header("Activity log:")
    if not log:
        ui.info("Nothing logged yet. Dust logs changes to the block list and to the phone.")
        return
    for e in reversed(log):
        ui.info(f"{e['when']}  {e['what']}")
    ui.info(f"{len(log)} total, newest last")


def _print_log(state: dict) -> None:
    if state["log"]:
        ui.header("Recent activity")
        for e in state["log"][:8]:
            ui.info(f"{e['when']}  {e['what']}")
