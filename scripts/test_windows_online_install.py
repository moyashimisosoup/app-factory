import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import build_windows_package as package
import windows_dist as w
import windows_online_install as install
import windows_online_prepare as online
import windows_signed_feed as signed
import windows_update_core as core
import windows_update_worker as worker

EXAMPLE = Path(__file__).resolve().parents[1] / "templates/windows-distribution/app-dist.example.json"


class GatedInstallTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.managed = self.root / "managed"
        self.data = self.root / "data"
        self.data.mkdir()
        self.canary = self.data / "fictional.txt"
        self.canary.write_text("preserve")
        self.p = w.read_json(EXAMPLE)
        self.policy = {"schema_version": 1, "owner": "example-owner", "repo": "sample-app",
                       "app_id": self.p["app_id"], "architecture": "x64", "channel": "preview",
                       "manifest_signer_sha256": "a"*64, "minimum_version": "0.1.0"}
        self.pe_pin = "b"*64

    def bundle(self, version):
        p = dict(self.p, version=version)
        src = self.root / ("src-"+version)
        src.mkdir()
        (src/p["exe"]).write_bytes(b"MZfixture-"+version.encode())
        (src/"dep.dll").write_bytes(b"MZfixture dependency")
        out = self.root / ("pkg-"+version)
        package.build(p, src, [p["exe"], "dep.dll"], out)
        (out/"manifest.p7s").write_bytes(b"synthetic mock CMS")
        return p, out

    def verify_cms(self, manifest, signature, pin):
        self.assertEqual(pin, self.policy["manifest_signer_sha256"])
        return hashlib.sha256(manifest.read_bytes()).hexdigest()

    def apply(self, p, folder, **kw):
        return install.apply_prepared(p, self.policy, self.pe_pin, self.managed, folder, **kw)

    def test_consent_no_changes(self):
        p, folder = self.bundle("0.2.0")
        with patch.object(online, "recheck") as check:
            with self.assertRaises(w.ValidationError):
                self.apply(p, folder)
            check.assert_not_called()
        self.assertFalse(self.managed.exists())

    def test_inventory_rejects_disguised_and_unsupported(self):
        d = self.root/"inventory"
        d.mkdir()
        (d/"Sample.exe").write_bytes(b"MZfixture")
        (d/"A.dll").write_bytes(b"MZfixture")
        self.assertEqual(install.pe_inventory(d, "Sample.exe"), ["A.dll", "Sample.exe"])
        for name, content in [("hidden.txt", b"MZtest"), ("unsafe.pyd", b"MZtest"),
                              ("run.cmd", b"echo no")]:
            bad = d/name
            bad.write_bytes(content)
            with self.assertRaises(w.ValidationError):
                install.pe_inventory(d, "Sample.exe")
            bad.unlink()

    def test_initial_update_and_failed_health_preserve_data(self):
        events = []
        def gate(folder, entry, pin):
            self.assertEqual(pin, self.pe_pin)
            self.assertEqual(install.pe_inventory(folder, entry), ["Sample.exe", "dep.dll"])
            events.append("pe")
            return True
        def smoke(exe):
            self.assertEqual(events[-1], "pe")
            events.append("smoke")
            return True
        a, pa = self.bundle("0.2.0")
        b, pb = self.bundle("0.3.0")
        c, pc = self.bundle("0.4.0")
        with patch.object(signed, "verify_cms", side_effect=self.verify_cms), \
             patch.object(install, "verify_pe_tree", side_effect=gate), \
             patch.object(worker, "smoke", side_effect=smoke):
            first = self.apply(a, pa, confirm_install=True)
            self.assertEqual(first["active"], "0.2.0")
            self.assertFalse(first["production_eligible"])
            second = self.apply(b, pb, confirm_install=True)
            self.assertEqual(second["active"], "0.3.0")
            self.assertEqual(second["previous"], "0.2.0")
            self.assertEqual(events, ["pe", "smoke", "pe", "pe", "smoke"])
        with patch.object(signed, "verify_cms", side_effect=self.verify_cms), \
             patch.object(install, "verify_pe_tree", side_effect=[True, True, w.ValidationError("bad publisher")]), \
             patch.object(worker, "smoke") as smoke_mock:
            with self.assertRaises(w.ValidationError):
                self.apply(c, pc, confirm_install=True)
            smoke_mock.assert_not_called()
        state = core.state_read(self.managed, self.p)
        self.assertEqual(state["active"], "0.3.0")
        self.assertEqual(state["previous"], "0.2.0")
        self.assertIsNotNone(state["pending"])
        core.recover(self.managed, self.p, confirm=True)
        self.assertEqual(core.rollback(self.managed, self.p, confirm=True)["active"], "0.2.0")
        self.assertEqual(self.canary.read_text(), "preserve")

    def test_manifest_tamper_stops_before_root_or_smoke(self):
        p, folder = self.bundle("0.2.0")
        (folder/(p["app_id"]+"-update.zip")).write_bytes(b"tampered")
        with patch.object(signed, "verify_cms", side_effect=self.verify_cms), \
             patch.object(worker, "smoke") as smoke:
            with self.assertRaises(w.ValidationError):
                self.apply(p, folder, confirm_install=True)
            smoke.assert_not_called()
        self.assertFalse(self.managed.exists())

    def test_latest_selects_target_and_no_update(self):
        p, folder = self.bundle("0.3.0")
        with patch.object(online, "prepare", return_value={"status":"no-eligible-newer-release"}) as prep, \
             patch.object(install, "apply_prepared") as apply:
            with self.assertRaises(w.ValidationError):
                install.run_online(self.p, self.policy, self.pe_pin, self.managed, folder)
            prep.assert_not_called()
            result = install.run_online(self.p, self.policy, self.pe_pin, self.managed, folder,
                                        confirm_network=True, confirm_install=True)
            self.assertEqual(result["status"], "no-eligible-newer-release")
            apply.assert_not_called()
            prep.return_value = {"status":"verified-handoff-candidate","version":"0.3.0"}
            install.run_online(self.p, self.policy, self.pe_pin, self.managed, folder,
                               confirm_network=True, confirm_install=True)
            self.assertEqual(apply.call_args.args[0]["version"], p["version"])

    def test_launch_is_gated(self):
        p, folder = self.bundle("0.2.0")
        with patch.object(signed, "verify_cms", side_effect=self.verify_cms), \
             patch.object(install, "verify_pe_tree", return_value=True), \
             patch.object(worker, "smoke", return_value=True):
            self.apply(p, folder, confirm_install=True)
        with patch.object(install, "verify_pe_tree", side_effect=w.ValidationError("untrusted")), \
             patch.object(install.subprocess, "run") as run:
            with self.assertRaises(w.ValidationError):
                install.launch(p, self.pe_pin, self.managed, confirm_launch=True)
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
