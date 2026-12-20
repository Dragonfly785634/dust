"""The rules for the block list: what an entry looks like, and how entries are combined.

An entry is stored in dust.json as {"name", "bundle_id", "domains"}. An entry that only
blocks a website has an empty bundle_id.
"""

import unicodedata

# Words in an app's name or bundle ID that mean blocking it could lock the user out.
RISKY = [
    (("authenticator", "authy", "duo mobile", "duosecurity"),
     "It may hold sign-in codes. Without it you could be locked out of your accounts."),
    (("company portal", "companyportal"),
     "Work or school access can stop working without it."),
    (("vpn", "wireguard", "tailscale", "anyconnect", "globalprotect"),
     "It looks like a VPN. Work or school access may depend on it."),
]


def clean_name(name: str) -> str:
    """Drop invisible characters (some App Store names contain them) and tidy the spaces."""
    visible = "".join(c for c in name if unicodedata.category(c) != "Cf")
    return " ".join(visible.split())


def entry(name: str, bundle_id: str = "", domains=()) -> dict:
    bundle_id = bundle_id.strip()
    return {"name": clean_name(name) or bundle_id, "bundle_id": bundle_id, "domains": list(domains)}


def key(e: dict) -> str:
    """What makes an entry unique."""
    return e["bundle_id"] or e["name"]


def not_listed(blocklist, entries) -> list:
    """The entries that aren't on the block list yet: no duplicates, sorted by name."""
    seen = {key(e) for e in blocklist}
    new = []
    for e in entries:
        if key(e) not in seen:
            seen.add(key(e))
            new.append(e)
    return _sorted(new)


def merge(blocklist, entries) -> list:
    """The block list with the new entries added."""
    return _sorted([*blocklist, *not_listed(blocklist, entries)])


def _sorted(entries) -> list:
    return sorted(entries, key=lambda e: (e["name"].casefold(), e["bundle_id"]))


def risk(e: dict):
    """Why blocking this app could cause trouble, or None."""
    text = f"{e['name']} {e['bundle_id']}".casefold()
    for words, reason in RISKY:
        if any(w in text for w in words):
            return reason
    return None


def collect(blocklist) -> tuple:
    """All bundle IDs and websites for the profile, de-duplicated and sorted."""
    bundles = sorted({e["bundle_id"] for e in blocklist if e["bundle_id"]})
    domains = sorted({d for e in blocklist for d in e["domains"]})
    return bundles, domains


def normalize_domain(text: str) -> str:
    """'https://www.Example.com/path' -> 'example.com'."""
    t = text.strip().lower()
    for prefix in ("https://", "http://"):
        if t.startswith(prefix):
            t = t[len(prefix):]
    t = t.split("/")[0]
    if t.startswith("www."):
        t = t[4:]
    return t


def looks_like_bundle_id(text: str) -> bool:
    parts = text.strip().split(".")
    return len(parts) >= 3 and all(parts) and " " not in text and "/" not in text
