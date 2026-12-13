"""Build the encrypted gift download. The private card key stays on this computer."""
import argparse
import base64
import os
import re
import secrets
from pathlib import Path
from tempfile import NamedTemporaryFile

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ROOT = Path(__file__).resolve().parents[1]
FILENAME = "Freedom-of-the-Hills-10th-Edition.epub"
MAGIC = b"IANGIFT1"
NONCE_LENGTH = 12


def read_key(path):
    value = path.read_bytes().strip()
    if not re.fullmatch(rb"[A-Za-z0-9_-]{43}", value):
        raise ValueError("The private gift key file is invalid.")
    key = base64.urlsafe_b64decode(value + b"=")
    if base64.urlsafe_b64encode(key).rstrip(b"=") != value:
        raise ValueError("The private gift key is not in its canonical encoding.")
    return key


def key_for_package(path, encrypted):
    if path.exists():
        return read_key(path)
    if encrypted.exists():
        raise ValueError("The existing encrypted book needs its original private key.")
    path.parent.mkdir(parents=True, exist_ok=True)
    # Only a complete 0600 file becomes visible, even if two packagers start together.
    with NamedTemporaryFile(dir=path.parent) as temporary:
        temporary.write(base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=") + b"\n")
        temporary.flush()
        os.fsync(temporary.fileno())
        try:
            os.link(temporary.name, path)
        except FileExistsError:
            pass
    return read_key(path)


def decrypt_book(payload, key):
    start = len(MAGIC)
    if not payload.startswith(MAGIC) or len(payload) < start + NONCE_LENGTH + 16:
        raise ValueError("The encrypted book format is invalid.")
    try:
        return AESGCM(key).decrypt(payload[start:start + NONCE_LENGTH], payload[start + NONCE_LENGTH:], MAGIC)
    except InvalidTag:
        raise ValueError("The encrypted book does not authenticate with this key.") from None


def package(source, encrypted, key_file):
    if len({path.resolve() for path in (source, encrypted, key_file)}) != 3:
        raise ValueError("Choose separate paths for the book, encrypted output and private key.")
    original = source.read_bytes()
    key = key_for_package(key_file, encrypted)
    if encrypted.exists() and decrypt_book(encrypted.read_bytes(), key) == original:
        return "Existing package verified"
    nonce = secrets.token_bytes(NONCE_LENGTH)
    payload = MAGIC + nonce + AESGCM(key).encrypt(nonce, original, MAGIC)
    if decrypt_book(payload, key) != original:
        raise ValueError("The decrypted book failed byte-for-byte verification.")
    encrypted.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=encrypted.parent, delete=False) as temporary:
        path = Path(temporary.name)
        try:
            temporary.write(payload)
            temporary.flush()
            os.fsync(temporary.fileno())
            path.replace(encrypted)
        finally:
            path.unlink(missing_ok=True)
    return "Created and verified encrypted book"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "data" / "for-ian" / FILENAME)
    parser.add_argument("--encrypted", type=Path, default=ROOT / "gift" / "book.enc")
    parser.add_argument("--key-file", type=Path, default=ROOT / "data" / "gift-book.key")
    args = parser.parse_args()
    try:
        print(package(args.source, args.encrypted, args.key_file))
    except (OSError, ValueError) as error:
        parser.exit(1, str(error) + "\n")
