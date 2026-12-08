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

    def test_pinned_profile_generates_pending_acceptance(self):
        import windows_adoption_evidence as e
        profile=w.read_json(EXAMPLE)
        with tempfile.TemporaryDirectory() as t:
            out=r.render(profile,Path(t)/"new",kit_commit="a"*40,app_commit="b"*40)
            record=e.read(out/"acceptance.json")
            self.assertEqual(record["app_id"],profile["app_id"])
            self.assertEqual(record["version"],w.plan(profile)["release_label"])
            self.assertEqual(record["kit_commit"],"a"*40)
            self.assertFalse(e.summarize(record)["record_complete"])

    def test_invalid_commits_refuse_before_creating_directory(self):
        profile=w.read_json(EXAMPLE)
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/"new"
            for kwargs in ({"kit_commit":"a"*40}, {"kit_commit":"main","app_commit":"b"*40}):
                with self.assertRaises(ValueError):
                    r.render(profile,out,**kwargs)
                self.assertFalse(out.exists())

    def test_old_invocation_still_generates_only_planning_files(self):
        with tempfile.TemporaryDirectory() as t:
            out=r.render(w.read_json(EXAMPLE),Path(t)/"new")
            self.assertEqual({p.name for p in out.iterdir()},
                             {"app-dist.json","distribution-plan.json","DISTRIBUTION.md"})
