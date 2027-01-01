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

    def receipt_source(self):
        import shutil
        source = self.base / "verified-source"
        shutil.copytree(self.folder, source)
        return source, core.digest_file(source / "receipt.json")

    def restore_receipt(self, source, pin, **options):
        from windows_receipt_recovery import restore_receipt
        p = self.b[0]
        args = dict(accepted_receipt_sha256=pin, confirm=True)
        args.update(options)
        return restore_receipt(self.root, p, source, **args)

    def test_receipt_only_restore_missing_and_corrupt(self):
        source, pin = self.receipt_source()
        dst = self.folder / "receipt.json"
        for damage in ("missing", "corrupt"):
            if damage == "missing":
                dst.unlink()
            else:
                dst.write_bytes(b"{broken")
            self.assertEqual(self.restore_receipt(source, pin)["status"], "receipt_restored")
            self.assertEqual(core.digest_file(dst), pin)
            self.assertEqual(self.restore_receipt(source, pin)["status"], "already_intact")
            self.preserved()

    def test_receipt_recovery_requires_original_pin_and_confirm(self):
        source, pin = self.receipt_source()
        dst = self.folder / "receipt.json"
        dst.write_bytes(b"broken")
        for supplied, options in (("0"*64, {}), (pin, {"confirm": False})):
            with self.assertRaises(w.ValidationError):
                self.restore_receipt(source, supplied, **options)
            self.assertEqual(dst.read_bytes(), b"broken")
        self.preserved()

    def test_receipt_recovery_refuses_changed_payload_or_unknown_path(self):
        source, pin = self.receipt_source()
        dst = self.folder / "receipt.json"
        dst.unlink()
        self.exe.write_bytes(b"changed")
        with self.assertRaises(w.ValidationError):
            self.restore_receipt(source, pin)
        self.assertFalse(dst.exists())
        self.exe.write_bytes(b"0.2.0")
        (self.folder / "unknown").mkdir()
        with self.assertRaises(w.ValidationError):
            self.restore_receipt(source, pin)
        self.assertFalse(dst.exists())
        self.preserved()

    def test_receipt_recovery_refuses_parseable_competing_receipt(self):
        source, pin = self.receipt_source()
        dst = self.folder / "receipt.json"
        dst.write_bytes(b'{"other":true}')
        with self.assertRaisesRegex(w.ValidationError, "manual review"):
            self.restore_receipt(source, pin)
        self.assertEqual(dst.read_bytes(), b'{"other":true}')
        self.preserved()

    def test_external_pin_capture_then_recover(self):
        import windows_receipt_evidence as evidence
        source, original_pin = self.receipt_source()
        directory = self.base / "offline-evidence"
        directory.mkdir()
        manifest_pin = self.b[3]
        p = self.b[0]
        captured = evidence.capture(self.root, p, source, directory,
                                    trusted_manifest_sha256=manifest_pin, confirm=True)
        self.assertEqual(captured["receipt_sha256"], original_pin)
        path = directory / "receipt-pin-0.2.0.json"
        original_bytes = path.read_bytes()
        self.assertEqual(evidence.capture(self.root, p, source, directory,
                                          trusted_manifest_sha256=manifest_pin, confirm=True), captured)
        self.assertEqual(path.read_bytes(), original_bytes)
        (self.folder / "receipt.json").unlink()
        pin = evidence.accepted_pin(self.root, p, directory, trusted_manifest_sha256=manifest_pin)
        self.assertEqual(self.restore_receipt(source, pin)["status"], "receipt_restored")
        self.preserved()

    def test_evidence_refuses_missing_original_or_wrong_manifest(self):
        import windows_receipt_evidence as evidence
        source, _ = self.receipt_source()
        directory = self.base / "offline-evidence"
        directory.mkdir()
        p, _, _, manifest_pin = self.b
        with self.assertRaises(w.ValidationError):
            evidence.capture(self.root, p, source, directory,
                             trusted_manifest_sha256="0"*64, confirm=True)
        self.assertEqual(list(directory.iterdir()), [])
        with self.assertRaises(w.ValidationError):
            evidence.capture(self.root, p, source, self.root,
                             trusted_manifest_sha256=manifest_pin, confirm=True)
        (self.folder / "receipt.json").unlink()
        with self.assertRaises(OSError):
            evidence.capture(self.root, p, source, directory,
                             trusted_manifest_sha256=manifest_pin, confirm=True)
        self.assertEqual(list(directory.iterdir()), [])
        self.preserved()

    def test_evidence_conflict_never_overwrites(self):
        import windows_receipt_evidence as evidence
        source, _ = self.receipt_source()
        directory = self.base / "offline-evidence"
        directory.mkdir()
        p, _, _, manifest_pin = self.b
        e = evidence.capture(self.root, p, source, directory,
                             trusted_manifest_sha256=manifest_pin, confirm=True)
        path = directory / "receipt-pin-0.2.0.json"
        e["receipt_sha256"] = "0"*64
        path.write_text(json.dumps(e), encoding="utf-8")
        prior = path.read_bytes()
        with self.assertRaisesRegex(w.ValidationError, "Conflicting prior"):
            evidence.capture(self.root, p, source, directory,
                             trusted_manifest_sha256=manifest_pin, confirm=True)
        self.assertEqual(path.read_bytes(), prior)
        with self.assertRaises(w.ValidationError):
            evidence.accepted_pin(self.root, p, directory, trusted_manifest_sha256="0"*64)
        self.preserved()
