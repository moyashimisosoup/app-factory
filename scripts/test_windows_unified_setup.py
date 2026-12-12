import tempfile
import unittest
from pathlib import Path
import windows_dist as w
import windows_update_core as core
import render_windows_unified_setup as u


class UnifiedSetupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.p = w.read_json(Path(__file__).resolve().parents[1] / "templates/windows-distribution/app-dist.example.json")
        self.install = self.root / (self.p["app_id"] + "-Setup.exe")
        self.maintenance = self.root / (self.p["app_id"] + "-Maintenance.exe")
        self.install.write_bytes(b"reviewed install")
        self.maintenance.write_bytes(b"reviewed maintenance")
        self.out = self.root / "unified.iss"
        self.digests = dict(install_sha256=core.digest_file(self.install),
                            maintenance_sha256=core.digest_file(self.maintenance))

    def render(self):
        u.render(self.p, self.out, child_root=self.root, **self.digests)

    def test_pinned_children_and_explicit_actions(self):
        self.render()
        txt = self.out.read_text(encoding="utf-8-sig")
        for value in (*self.digests.values(), "CreateUninstallRegKey=no",
                      "AFOPERATION", "AFMAINTENANCE", "RegistrationState",
                      "AppFactoryApps.Entry.", "reinstall", "ChildRun"):
            self.assertIn(value, txt)
        self.assertNotIn("@@", txt)
        with self.assertRaises(FileExistsError):
            self.render()

    def test_modified_child_rejected(self):
        self.maintenance.write_bytes(b"changed")
        with self.assertRaisesRegex(w.ValidationError, "Child hash"):
            self.render()
        self.assertFalse(self.out.exists())

    def test_incompatible_profile_refused(self):
        self.p["rollback_policy"] = "backup-required"
        with self.assertRaises(w.ValidationError):
            self.render()
        self.assertFalse(self.out.exists())
