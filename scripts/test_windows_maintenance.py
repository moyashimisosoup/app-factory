import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import windows_dist as w
import windows_update_core as core
import windows_maintenance as maintenance


class RepairTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.p = w.read_json(Path(__file__).resolve().parents[1] / "templates/windows-distribution/app-dist.example.json")
        self.root = core.initialize(self.base / "managed", self.p)
        self.data = self.base / "keep.txt"
        self.data.write_bytes(b"keep")
        self.a = self.package("0.1.0")
        self.b = self.package("0.2.0")
        for p, m, z, d in (self.a, self.b):
            core.apply(self.root, p, m, z, trusted_manifest_sha256=d,
                       confirm=True, health=lambda _: True)
        self.folder = self.root / "versions" / "0.2.0"
        self.exe = self.folder / self.p["exe"]
        self.state = (self.root / core.STATE).read_bytes()

    def package(self, version, suffix=""):
        p = dict(self.p, version=version)
        z = self.base / (version + suffix + ".zip")
        with zipfile.ZipFile(z, "w") as archive:
            archive.writestr(p["exe"], version.encode())
            archive.writestr("runtime/data.bin", b"runtime" + suffix.encode())
        raw = z.read_bytes()
        m = self.base / (version + suffix + ".json")
        m.write_text(json.dumps(dict(schema_version=1, app_id=p["app_id"],
            architecture=p["architecture"], channel=p["channel"], version=version,
            filename=z.name, size=len(raw), sha256=hashlib.sha256(raw).hexdigest())), encoding="utf-8")
        return p, m, z, core.digest_file(m)

    def repair(self, bundle=None, **kwargs):
        p, m, z, d = bundle or self.b
        options = dict(trusted_manifest_sha256=d, confirm=True, health=lambda _: True)
        options.update(kwargs)
        return maintenance.repair(self.root, p, m, z, **options)

    def preserved(self):
        self.assertEqual((self.root / core.STATE).read_bytes(), self.state)
        self.assertEqual(self.data.read_bytes(), b"keep")
        self.assertTrue(core.verify_version(self.root, self.p, "0.1.0").is_file())

    def test_missing_and_corrupt_then_idempotent(self):
        self.exe.write_bytes(b"broken")
        (self.folder / "runtime/data.bin").unlink()
        (self.folder / "runtime").rmdir()
        self.assertEqual(self.repair()["restored_files"], 2)
        self.assertEqual(self.exe.read_bytes(), b"0.2.0")
        self.assertEqual(self.repair()["restored_files"], 0)
        self.preserved()

    def test_unknown_file_refuses_without_overwrite(self):
        self.exe.write_bytes(b"broken")
        other = self.folder / "unknown.txt"
        other.write_bytes(b"other")
        with self.assertRaisesRegex(w.ValidationError, "Unknown"):
            self.repair()
        self.assertEqual(self.exe.read_bytes(), b"broken")
        self.assertEqual(other.read_bytes(), b"other")
        self.preserved()

    def test_other_version_or_same_version_other_package_refused(self):
        self.exe.write_bytes(b"broken")
        with self.assertRaisesRegex(w.ValidationError, "exact active"):
            self.repair(self.a)
        with self.assertRaisesRegex(w.ValidationError, "Original receipt"):
            self.repair(self.package("0.2.0", "-other"))
        self.assertEqual(self.exe.read_bytes(), b"broken")
        self.preserved()

    def test_bad_digest_health_and_confirmation(self):
        self.exe.write_bytes(b"broken")
        for options in (dict(trusted_manifest_sha256="0"*64),
                        dict(health=lambda _: False), dict(confirm=False)):
            with self.assertRaises(w.ValidationError):
                self.repair(**options)
            self.assertEqual(self.exe.read_bytes(), b"broken")
        self.preserved()

    def test_interrupted_repair_can_retry(self):
        self.exe.write_bytes(b"broken")
        (self.folder / "runtime/data.bin").write_bytes(b"broken")
        original = maintenance.os.replace
        def interrupted(src, dst):
            if Path(dst) == self.folder / "runtime/data.bin":
                raise OSError("simulated interruption")
            return original(src, dst)
        with patch.object(maintenance.os, "replace", side_effect=interrupted):
            with self.assertRaises(OSError):
                self.repair()
        self.preserved()
        self.assertEqual(self.repair()["restored_files"], 1)
        self.preserved()

    def test_lock_and_missing_receipt_refuse(self):
        with core.locked(self.root):
            with self.assertRaisesRegex(w.ValidationError, "busy"):
                self.repair()
        (self.folder / "receipt.json").unlink()
        with self.assertRaises(OSError):
            self.repair()
        self.preserved()

    def test_explicit_receipt_restore_for_missing_and_unreadable_metadata(self):
        receipt = self.folder / "receipt.json"
        expected = receipt.read_bytes()
        receipt.write_bytes(b"corrupt")
        self.assertTrue(self.repair(restore_receipt=True)["restored"])
        self.assertEqual(receipt.read_bytes(), expected)
        receipt.unlink()
        self.assertTrue(self.repair(restore_receipt=True)["restored"])
        self.assertEqual(receipt.read_bytes(), expected)
        self.assertFalse(self.repair(restore_receipt=True)["restored"])
        self.preserved()

    def test_receipt_restore_refuses_conflicting_evidence(self):
        receipt = self.folder / "receipt.json"
        original = json.loads(receipt.read_bytes())
        original["manifest_sha256"] = "0" * 64
        conflict = json.dumps(original).encode()
        receipt.write_bytes(conflict)
        with self.assertRaisesRegex(w.ValidationError, "Readable receipt"):
            self.repair(restore_receipt=True)
        self.assertEqual(receipt.read_bytes(), conflict)

        receipt.write_bytes(b"corrupt")
        other = self.package("0.2.0", "-other")
        with self.assertRaisesRegex(w.ValidationError, "payload bytes"):
            self.repair(other, restore_receipt=True)
        with self.assertRaisesRegex(w.ValidationError, "trust digest"):
            self.repair(restore_receipt=True, trusted_manifest_sha256="0" * 64)
        (self.folder / "unexpected").mkdir()
        with self.assertRaisesRegex(w.ValidationError, "inventory"):
            self.repair(restore_receipt=True)
        self.assertEqual(receipt.read_bytes(), b"corrupt")
        self.preserved()

    def test_receipt_restore_cannot_bypass_payload_repair(self):
        receipt = self.folder / "receipt.json"
        receipt.unlink()
        self.exe.write_bytes(b"damaged")
        with self.assertRaisesRegex(w.ValidationError, "payload bytes"):
            self.repair(restore_receipt=True)
        self.assertFalse(receipt.exists())
        self.assertEqual(self.exe.read_bytes(), b"damaged")
        self.preserved()
