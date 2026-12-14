import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import windows_dist as w
import windows_update_core as core
import windows_fixed_runtime as runtime


class FixedRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.p = w.read_json(Path(__file__).resolve().parents[1] / "templates/windows-distribution/app-dist.example.json")
        self.install = self.base / "install"
        self.install.mkdir()
        self.a = self.bundle("0.1.0")
        self.b = self.bundle("0.2.0")
        for name in (*runtime.FILES, runtime.RECEIPT):
            (self.install / name).write_bytes((self.a[0] / name).read_bytes())
        self.other = self.install / "unrelated.txt"
        self.other.write_bytes(b"keep")

    def bundle(self, version):
        p = dict(self.p, version=version)
        source = self.base / version
        source.mkdir()
        for name in runtime.FILES:
            (source / name).write_bytes((version + name).encode())
        core.atomic_json(source / runtime.RECEIPT, runtime.receipt(source, p))
        return source, p, core.digest_file(source / runtime.RECEIPT)

    def restore(self, bundle):
        return runtime.restore(self.install, *bundle)

    def test_repair_and_upgrade(self):
        (self.install / "AFLauncher.exe").unlink()
        (self.install / "af-update-worker.exe").write_bytes(b"broken")
        self.assertEqual(self.restore(self.a), 2)
        self.assertEqual(self.restore(self.a), 0)
        self.assertEqual(self.restore(self.b), len(runtime.FILES))
        self.assertEqual(self.restore(self.b), 0)
        self.assertEqual(self.other.read_bytes(), b"keep")
        with self.assertRaisesRegex(w.ValidationError, "downgrade"):
            self.restore(self.a)

    def test_refuse_missing_receipt_and_corrupt_source(self):
        receipt = self.install / runtime.RECEIPT
        saved = receipt.read_bytes()
        receipt.unlink()
        with self.assertRaises(OSError):
            self.restore(self.a)
        receipt.write_bytes(saved)
        (self.b[0] / "AFLauncher.exe").write_bytes(b"unexpected")
        with self.assertRaisesRegex(w.ValidationError, "bytes mismatch"):
            self.restore(self.b)
        self.assertEqual((self.install / "AFLauncher.exe").read_bytes(),
                         (self.a[0] / "AFLauncher.exe").read_bytes())

    def test_interruption_is_retryable(self):
        original = runtime.os.replace
        def interrupted(src, dst):
            if Path(dst) == self.install / "af-update-worker.exe":
                raise OSError("interrupted")
            return original(src, dst)
        with patch.object(runtime.os, "replace", side_effect=interrupted):
            with self.assertRaises(OSError):
                self.restore(self.b)
        self.assertEqual(runtime.read_receipt(self.install / runtime.RECEIPT, self.p)["version"], "0.1.0")
        self.restore(self.b)
        self.assertEqual(runtime.read_receipt(self.install / runtime.RECEIPT, self.p)["version"], "0.2.0")

    def test_owned_directory_refused(self):
        target = self.install / "AFLauncher.exe"
        target.unlink()
        target.mkdir()
        with self.assertRaises(w.ValidationError):
            self.restore(self.b)
        self.assertEqual(self.other.read_bytes(), b"keep")
