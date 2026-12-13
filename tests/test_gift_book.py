import base64
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
try:
    from gift.package_book import MAGIC, decrypt_book, package, read_key
    HAVE_CRYPTOGRAPHY = True
except ModuleNotFoundError as error:
    if error.name != "cryptography":
        raise
    HAVE_CRYPTOGRAPHY = False


@unittest.skipUnless(HAVE_CRYPTOGRAPHY, "Gift packaging needs the optional cryptography dependency")
class GiftBookTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "source.epub"
        self.source.write_bytes(b"PK\x03\x04Synthetic private test book.")
        self.key_path = self.root / "private" / "book.key"
        self.encrypted = self.root / "public" / "book.enc"
        package(self.source, self.encrypted, self.key_path)

    def test_stable_rebuild_and_changed_source(self):
        key = read_key(self.key_path)
        initial = self.encrypted.read_bytes()
        self.assertEqual(self.key_path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(len(key), 32)
        self.assertEqual(decrypt_book(initial, key), self.source.read_bytes())
        package(self.source, self.encrypted, self.key_path)
        self.assertEqual(self.encrypted.read_bytes(), initial)
        self.source.write_bytes(b"PK\x03\x04Changed synthetic edition.")
        package(self.source, self.encrypted, self.key_path)
        updated = self.encrypted.read_bytes()
        self.assertNotEqual(initial[len(MAGIC):len(MAGIC)+12], updated[len(MAGIC):len(MAGIC)+12])
        self.assertTrue(decrypt_book(updated, key) == self.source.read_bytes())
        self.assertTrue(read_key(self.key_path) == key)

    def test_refuses_to_overwrite_on_tampering_key_loss_or_wrong_key(self):
        initial = bytearray(self.encrypted.read_bytes())
        initial[-1] ^= 1
        self.encrypted.write_bytes(initial)
        with self.assertRaisesRegex(ValueError, "authenticate"):
            package(self.source, self.encrypted, self.key_path)
        self.key_path.unlink()
        with self.assertRaisesRegex(ValueError, "original private key"):
            package(self.source, self.encrypted, self.key_path)
        self.assertFalse(self.key_path.exists())
        self.key_path.write_bytes(base64.urlsafe_b64encode(bytes(32)).rstrip(b"="))
        with self.assertRaisesRegex(ValueError, "authenticate"):
            package(self.source, self.encrypted, self.key_path)
        self.assertEqual(self.encrypted.read_bytes(), initial)

    @unittest.skipUnless(shutil.which("node"), "Browser Web Crypto check needs Node")
    def test_browser_download(self):
        subprocess.run(["node", ROOT / "tests" / "verify_gift_download.cjs", self.source,
                        self.encrypted, self.key_path], check=True, capture_output=True, timeout=30)
