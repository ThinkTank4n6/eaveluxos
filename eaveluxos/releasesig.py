# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.23: updates signed with a key that is kept off GitHub.

Until now an update was checked against SHA256SUMS.txt, a list published
beside it in the same release. That catches a damaged download. It can't
catch a release someone else published: whoever can publish on the
project's GitHub account publishes the list too, and with automatic
updates on, their program runs on every computer that runs this app.

So the list is signed (Ed25519) by the project's owner, with a key that
lives on his computer and nowhere on GitHub, and this app carries the
matching public keys (KEYS). When KEYS has a key, an update is installed
only if the release has SHA256SUMS.txt.sig and it verifies. What is signed
is the version and the list together, so the signed list of an old version
can't be offered again under a new version's name.

    EaveLuxOS-cli release-key new [file]            make a key (once)
    EaveLuxOS-cli release-sign VERSION SHA256SUMS.txt [key file]

KEYS was empty until 4.45.31, and updates were checked against the list
only. A copy of 4.45.30 or older still is: it installs 4.45.31 that way,
and from then on asks for the signature.

What this doesn't do: if the account is taken over and the owner then
signs a build he didn't check, it's signed. And a key that is lost can't
be replaced by an update (the update that would pin a new one must be
signed by the old one): keep a copy somewhere safe, or pin two.
"""
import base64
import binascii
from pathlib import Path

# The project's release keys: base64 of the 32-byte Ed25519 public key, as
# "release-key new" prints it. Any one of them may sign a release.
#
# 4.45.31: the first key, made by the project's owner on his own computer on
# 2026-12-23. From this version on, a copy of the app installs an update only
# if that release's SHA256SUMS.txt.sig verifies with a key listed here.
# Never take a key out, and never replace one, in a release that isn't itself
# signed by a key the copies in use already carry: they would refuse it.
KEYS: tuple = (
    "SNxSUDin8Dr/bKceI5UkR/5PG6oC1FMq9IVmUrCRWDQ=",
)

SIG_NAME = "SHA256SUMS.txt.sig"
KIND = "eaveluxos-sig-v1"
CONTEXT = b"EaveLuxOS release v1\n"
MAX_SIG = 600                      # characters; a real one is about 150


class BadSignature(Exception):
    """Said to the user as it is."""


def required(keys=None) -> bool:
    return bool(KEYS if keys is None else keys)


def _ed25519():
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric import ed25519
    except ImportError:
        raise BadSignature('Checking a release\'s signature needs the "cryptography" package, which this copy '
                           "doesn't have. Download the new version from the release page.") from None
    return ed25519, InvalidSignature


def message(version: str, sums: bytes) -> bytes:
    """Exactly what is signed: the version, then the list as published."""
    v = str(version).strip().lstrip("v")
    if not v or len(v) > 40 or any(c not in "0123456789." for c in v):
        raise BadSignature(f"{version!r} isn't a version number like 4.45.23.")
    return CONTEXT + v.encode("ascii") + b"\n" + bytes(sums)


def _b64(text: str, size: int, what: str) -> bytes:
    try:
        raw = base64.b64decode(text.encode("ascii"), validate=True)
    except (binascii.Error, ValueError, UnicodeEncodeError):
        raise BadSignature(f"The release's signature has a damaged {what}.") from None
    if len(raw) != size:
        raise BadSignature(f"The release's signature has a damaged {what}.")
    return raw


def verify(version: str, sums: bytes, sig_text: str, keys=None) -> str:
    """Returns the key that signed (as pinned), or raises BadSignature."""
    keys = KEYS if keys is None else keys
    if not keys:
        raise BadSignature("This copy has no release key to check a signature with.")
    parts = str(sig_text)[:MAX_SIG + 1].split()
    if len(str(sig_text)) > MAX_SIG or len(parts) != 3 or parts[0] != KIND:
        raise BadSignature("The release's signature isn't in a form this version knows.")
    pub, sig = _b64(parts[1], 32, "key"), _b64(parts[2], 64, "signature")
    pinned = {_b64(k, 32, "pinned key"): k for k in keys}
    if pub not in pinned:
        raise BadSignature("This release is signed, but not with the project's key. It wasn't installed.")
    ed25519, InvalidSignature = _ed25519()
    try:
        ed25519.Ed25519PublicKey.from_public_bytes(pub).verify(sig, message(version, sums))
    except InvalidSignature:
        raise BadSignature("This release's signature doesn't match its list of downloads (or its version). "
                           "It wasn't installed.") from None
    return pinned[pub]


# ------------------------------------------------------------ the owner's side
def new_key(path: Path, passphrase: str) -> str:
    """Make a key, save it encrypted with the passphrase, return the public key."""
    ed25519, _ = _ed25519()
    from cryptography.hazmat.primitives import serialization
    path = Path(path)
    if path.exists():
        raise BadSignature(f"{path} already exists. A key is never written over: choose another name.")
    if len(passphrase) < 12:
        raise BadSignature("Use a passphrase of 12 characters or more: it is all that protects the key's file.")
    key = ed25519.Ed25519PrivateKey.generate()
    pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                            serialization.BestAvailableEncryption(passphrase.encode("utf-8")))
    with open(path, "xb") as f:                 # "x": never over an existing key
        f.write(pem)
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return public_of(key)


def public_of(key) -> str:
    from cryptography.hazmat.primitives import serialization
    raw = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return base64.b64encode(raw).decode("ascii")


def load_key(path: Path, passphrase: str):
    _ed25519()
    from cryptography.hazmat.primitives import serialization
    try:
        key = serialization.load_pem_private_key(Path(path).read_bytes(), passphrase.encode("utf-8"))
    except FileNotFoundError:
        raise BadSignature(f"There's no key at {path}.") from None
    except (ValueError, TypeError):
        raise BadSignature("That passphrase doesn't open the key (or the file isn't a key).") from None
    return key


def sign(version: str, sums: bytes, key) -> str:
    """The text of SHA256SUMS.txt.sig."""
    sig = key.sign(message(version, sums))
    return f"{KIND} {public_of(key)} {base64.b64encode(sig).decode('ascii')}\n"
