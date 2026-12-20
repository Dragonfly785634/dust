"""Build the dust-lock configuration profile (.mobileconfig)."""

import plistlib
import uuid

from ..config import PROGRAM_NAME, PROFILE_ID


def _sub_uuid(profile_uuid: str, name: str) -> str:
    # Stable per-payload UUIDs, so an update replaces payloads instead of duplicating them.
    return str(uuid.uuid5(uuid.UUID(profile_uuid), name)).upper()


def deny_list_urls(domains) -> list:
    urls = []
    for d in domains:
        for host in (d, "www." + d):
            urls.append(f"https://{host}")
            urls.append(f"http://{host}")
    return urls


def build_profile(bundle_ids, domains, version: int, profile_uuid: str) -> bytes:
    """Return the profile as plist bytes.

    bundle_ids: apps that can't be installed or opened (supervised only).
    domains:    sites blocked by the built-in web content filter (supervised only).
    """
    restrictions = {
        "PayloadType": "com.apple.applicationaccess",
        "PayloadIdentifier": f"{PROFILE_ID}.restrictions",
        "PayloadUUID": _sub_uuid(profile_uuid, "restrictions"),
        "PayloadVersion": 1,
        "PayloadDisplayName": "Dust restrictions",
        # Dust only blocks what's on the block list; it adds no other limits to the phone.
        # The single, deliberate exit: Erase All Content and Settings stays available.
        "allowEraseContentAndSettings": True,
    }
    if bundle_ids:
        # iOS 15+. Apple deprecated this key in iOS 27 in favour of declarative
        # management; Dust verifies the block on the device after installing.
        restrictions["blockedAppBundleIDs"] = list(bundle_ids)

    payloads = [restrictions]

    if domains:
        payloads.append({
            "PayloadType": "com.apple.webcontent-filter",
            "PayloadIdentifier": f"{PROFILE_ID}.webfilter",
            "PayloadUUID": _sub_uuid(profile_uuid, "webfilter"),
            "PayloadVersion": 1,
            "PayloadDisplayName": "Dust web filter",
            "FilterType": "BuiltIn",
            "AutoFilterEnabled": False,
            "DenyListURLs": deny_list_urls(domains),
        })

    n = len(bundle_ids)
    profile = {
        "PayloadType": "Configuration",
        "PayloadIdentifier": PROFILE_ID,
        "PayloadUUID": profile_uuid.upper(),
        "PayloadVersion": 1,
        "PayloadDisplayName": "Dust lock",
        "PayloadOrganization": PROGRAM_NAME,
        "PayloadDescription": (
            f"Blocks {n} app bundle ID{'s' if n != 1 else ''} and {len(domains)} website"
            f"{'s' if len(domains) != 1 else ''}. Version {version}. "
            "Remove only by erasing this iPhone."
        ),
        "PayloadScope": "System",
        "PayloadRemovalDisallowed": True,
        "PayloadContent": payloads,
    }
    return plistlib.dumps(profile)


def new_profile_uuid() -> str:
    return str(uuid.uuid4()).upper()
