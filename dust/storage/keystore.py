"""The supervision key: create it, keep it encrypted, unlock it briefly, back it up.

On disk the private key is always password-encrypted. pymobiledevice3 needs an
unencrypted PEM file (key + certificate), so `unlocked()` writes one into a private
temporary folder for the length of an operation and deletes it afterwards.
"""

import json
import os
import shutil
import tempfile
import zipfile
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from ..config import KEY_FILE, PROGRAM_NAME, PAIR_DIR, DUST_FILE, WORKING_DIRECTORY, ensure_dirs


class WrongPassword(Exception):
    pass


def exists() -> bool:
    return KEY_FILE.exists()


def create(password: str, overwrite: bool = False) -> None:
    if KEY_FILE.exists() and not overwrite:
        raise FileExistsError(f"A supervision key already exists at {KEY_FILE}")
    ensure_dirs()
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, PROGRAM_NAME)])
    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=365 * 20))
        .sign(key, hashes.SHA256())
    )
    data = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.BestAvailableEncryption(password.encode()),
    ) + cert.public_bytes(serialization.Encoding.PEM)
    _write_private(KEY_FILE, data)


def _load(password: str, data: bytes = None):
    data = KEY_FILE.read_bytes() if data is None else data
    try:
        key = serialization.load_pem_private_key(data, password=password.encode())
    except (ValueError, TypeError) as e:
        raise WrongPassword("That password doesn't unlock the supervision key.") from e
    cert = x509.load_pem_x509_certificate(data)
    return key, cert


def check_password(password: str) -> bool:
    try:
        _load(password)
        return True
    except WrongPassword:
        return False


def certificate_der() -> bytes:
    """The public certificate (no password needed)."""
    cert = x509.load_pem_x509_certificate(KEY_FILE.read_bytes())
    return cert.public_bytes(serialization.Encoding.DER)


@contextmanager
def unlocked(password: str):
    """Yield the path of a temporary, unencrypted keybag that pymobiledevice3 can read."""
    key, cert = _load(password)
    plain = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption(),
    ) + cert.public_bytes(serialization.Encoding.PEM)
    tmpdir = tempfile.mkdtemp(prefix="dust-")
    os.chmod(tmpdir, 0o700)
    path = Path(tmpdir) / "keybag.pem"
    try:
        _write_private(path, plain)
        yield path
    finally:
        try:
            path.write_bytes(b"\0" * len(plain))
        except OSError:
            pass
        shutil.rmtree(tmpdir, ignore_errors=True)


def _write_private(path: Path, data: bytes) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)


# ---------------------------------------------------------------- backup / restore

def export_bundle(dest: Path) -> Path:
    """Zip the key, pair records and state into a folder or a new .zip file.

    The key stays password-protected; the pair records and state are not encrypted.
    """
    dest = Path(dest)
    if dest.is_dir():
        dest = dest / f"dust-key-backup-{datetime.now():%Y%m%d-%H%M%S}.zip"
    elif dest.suffix.lower() != ".zip":
        raise ValueError(f"{dest} isn't a folder that exists or a .zip file name.")
    with open(dest, "xb") as f:  # x: never overwrite an earlier backup
        try:
            dest.chmod(0o600)
        except OSError:
            pass  # e.g. on a Windows drive under /mnt/c
        try:
            with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as z:
                for p in (KEY_FILE, DUST_FILE):
                    if p.exists():
                        z.write(p, p.name)
                if PAIR_DIR.exists():
                    for p in PAIR_DIR.iterdir():
                        if p.is_file():
                            z.write(p, f"pair_records/{p.name}")
        except BaseException:
            dest.unlink(missing_ok=True)  # don't leave half a backup behind
            raise
    return dest


def read_bundle(src: Path) -> dict:
    """The files in a backup as {where they go: contents}. Raises ValueError if it isn't a good one."""
    files = {}
    try:
        with zipfile.ZipFile(src) as z:
            for n in z.namelist():
                # Only take the files Dust writes; ignore anything else.
                if n == KEY_FILE.name:
                    files[KEY_FILE] = z.read(n)
                elif n == DUST_FILE.name:
                    files[DUST_FILE] = z.read(n)
                elif n.startswith("pair_records/") and "/" not in n[len("pair_records/"):] and n.endswith(".plist"):
                    files[PAIR_DIR / n.split("/", 1)[1]] = z.read(n)
        if DUST_FILE in files and not isinstance(json.loads(files[DUST_FILE]), dict):
            raise ValueError
    except (zipfile.BadZipFile, ValueError) as e:
        raise ValueError("That file is damaged or isn't a Dust key backup.") from e
    if KEY_FILE not in files:
        raise ValueError("That file isn't a Dust key backup (no supervision key inside).")
    return files


def bundle_unlocks(src: Path, password: str) -> bool:
    """Whether the password fits the key in a backup. Changes nothing."""
    try:
        _load(password, read_bundle(src)[KEY_FILE])
        return True
    except WrongPassword:
        return False


def import_bundle(src: Path, overwrite: bool = False):
    """Restore a backup. Returns a backup of the data it replaced, or None if there was none."""
    if KEY_FILE.exists() and not overwrite:
        raise FileExistsError("This computer already has a supervision key. Use overwrite to replace it.")
    files = read_bundle(src)
    ensure_dirs()
    replaced = None
    if KEY_FILE.exists() or DUST_FILE.exists():
        replaced = export_bundle(WORKING_DIRECTORY / f"before-import-{datetime.now():%Y%m%d-%H%M%S-%f}.zip")
    for target, data in files.items():
        _write_private(target, data)
    return replaced
