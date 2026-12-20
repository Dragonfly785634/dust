"""Listing the phone's apps and choosing which to block."""

from .. import ui
from ..core import blocklist
from ..services import connection, restrictions
from ..services.connection import DeviceError
from .connection import connect_usb


def show_installed_apps() -> None:
    """Read the apps on the connected iPhone and print them."""
    ui.info("Reading apps. Unlock the iPhone and tap 'Trust' if it asks.")
    try:
        apps = connection.installed_apps()
    except DeviceError as e:
        ui.error(str(e))
        return

    ui.header("Apps on this iPhone:")
    if not apps:
        ui.info("No installed apps found.")
        return
    _print_table(apps)
    ui.info(f"{len(apps)} app(s)")


def show_block_list(entries) -> None:
    show_entries("Block list:", entries, empty="The block list is empty.")


def show_entries(title: str, entries, empty: str) -> None:
    ui.header(title)
    if not entries:
        ui.info(empty)
        return
    _print_table([(e["name"], ", ".join(filter(None, [e["bundle_id"], *e["domains"]]))) for e in entries])
    ui.info(f"{len(entries)} total")


def _print_table(rows) -> None:
    width = max(len(name) for name, _ in rows)
    for name, detail in rows:
        ui.info(f"{name:<{width}}  {detail}")


def pick_from_phone(blocked) -> list:
    """Let the user tick apps on the phone that aren't in `blocked` yet. Returns new entries."""
    connect_usb()
    ui.info("Reading apps. Unlock the iPhone and tap 'Trust' if it asks.")
    try:
        installed = connection.installed_apps()
    except DeviceError as e:
        ui.error(str(e))
        return []

    available = blocklist.not_listed(blocked, [blocklist.entry(name, bid) for name, bid in installed])
    if not available:
        ui.info("Every app on this iPhone is already on the block list." if installed
                else "No installed apps found.")
        return []

    by_id = {e["bundle_id"]: e for e in available}
    choices = [ui.Choice(f"{e['name']}  ({bid})", bid) for bid, e in by_id.items()]
    picked = ui.checkbox_search("Apps to add:", choices)
    while not picked and ui.confirm("No apps ticked (space ticks an app). Go back to the list?"):
        picked = ui.checkbox_search("Apps to add:", choices)
    return [by_id[bid] for bid in picked if _accept_risk(by_id[bid])]


def _accept_risk(app: dict) -> bool:
    reason = blocklist.risk(app)
    if reason is None:
        return True
    ui.warn(f"{app['name']}: {reason}")
    return ui.confirm(f"Block {app['name']} anyway?", default=False)


def choose_apps(state: dict) -> list:
    """Review the block list: untick to unblock, or add more. Updates state; the caller saves it."""
    entries = list(state["blocklist"])
    selected = {blocklist.key(e) for e in entries}

    while True:
        if entries:
            choices = []
            for e in entries:
                detail = ", ".join(filter(None, [e["bundle_id"], *e["domains"]]))
                choices.append(ui.Choice(f"{e['name']}  ({detail})", blocklist.key(e),
                                         checked=blocklist.key(e) in selected))
            selected = set(ui.checkbox("Blocked apps (space unticks an app to unblock it, enter when done):", choices))

        action = ui.select(
            f"{len(selected)} selected. Next:",
            ["Done", "Add apps from the phone", "Add a custom app or website", "Change selection"],
        )
        if action == "Done":
            if not selected and not ui.confirm("Nothing is selected. Continue anyway?", default=False):
                continue
            break
        new = []
        if action == "Add apps from the phone":
            new = pick_from_phone(entries)
        elif action == "Add a custom app or website":
            app = _ask_custom()
            new = [app] if app else []
        entries = blocklist.merge(entries, new)
        selected |= {blocklist.key(e) for e in new}

    chosen = [e for e in entries if blocklist.key(e) in selected]
    restrictions.set_block_list(state, chosen)
    return chosen


def _ask_custom():
    kind = ui.select("What are you adding?", ["An app (bundle ID)", "A website", "Cancel"])
    if kind == "Cancel":
        return None
    if kind.startswith("An app"):
        bid = ui.text("Bundle ID (e.g. com.example.app):",
                      validate=lambda t: blocklist.looks_like_bundle_id(t) or "That doesn't look like a bundle ID")
        name = ui.text("A name for it:", default=bid.split(".")[-1])
        domain = ui.text("Its website, to block too (optional):")
        domains = (blocklist.normalize_domain(domain),) if domain.strip() else ()
        return blocklist.entry(name, bid, domains)
    site = blocklist.normalize_domain(ui.text("Website (e.g. example.com):",
                                              validate=lambda t: "." in t or "Enter a domain like example.com"))
    return blocklist.entry(site, domains=(site,))


def summary(apps) -> None:
    bundles, domains = blocklist.collect(apps)
    ui.info("Blocking: " + (", ".join(a["name"] for a in apps) or "nothing"))
    ui.info(f"  {len(bundles)} bundle IDs, {len(domains)} websites")
