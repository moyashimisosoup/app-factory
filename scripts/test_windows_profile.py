import tempfile
from pathlib import Path
import unittest
import windows_dist as w
import render_windows_profile as r

EXAMPLE=Path(__file__).resolve().parents[1]/"templates/windows-distribution/app-dist.example.json"

class ProfileTests(unittest.TestCase):
    def test_generate_two_independent_apps(self):
        p=w.read_json(EXAMPLE)
        second=dict(p,app_id="second-fixture",exe="Second.exe",installer_guid="659c221e-f056-4e2c-9f67-2aacd89d99fa")
        with tempfile.TemporaryDirectory() as t:
            for label,profile in (("first",p),("second",second)):
                out=r.render(profile,Path(t)/label)
                self.assertEqual(w.read_json(out/"app-dist.json"),profile)
                self.assertEqual(w.read_json(out/"distribution-plan.json")["app_id"],profile["app_id"])
                self.assertIn("NOT a production installer",(out/"DISTRIBUTION.md").read_text(encoding="utf-8"))
            self.assertNotEqual(w.plan(p)["paths"],w.plan(second)["paths"])
            self.assertNotEqual(w.plan(p)["stable_registry_key"],w.plan(second)["stable_registry_key"])
    def test_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/"already"
            out.mkdir()
            marker=out/"keep.txt";marker.write_bytes(b"keep")
            with self.assertRaises(FileExistsError): r.render(w.read_json(EXAMPLE),out)
            self.assertEqual(marker.read_bytes(),b"keep")
