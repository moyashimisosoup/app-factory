import ast
import copy
import json
from pathlib import Path
import tempfile
import unittest
import render_windows_fixed_setup as fixed
import windows_dist as w

EXAMPLE = Path(__file__).resolve().parents[1] / "templates/windows-distribution/app-dist.example.json"

class FixedSetupTests(unittest.TestCase):
    def setUp(self):
        self.p = w.read_json(EXAMPLE)
        self.config = {"schema_version": 1, "profile": self.p,
                       "feed_policy": {"schema_version":1,"owner":"example-owner","repo":"example-app",
                           "app_id":self.p["app_id"],"architecture":"x64","channel":"preview",
                           "manifest_signer_sha256":"a"*64,"minimum_version":"0.1.0"},
                       "pe_signer_sha256":"b"*64}
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.local = Path(self.temp.name)

    def test_embedded_constants_and_no_overwrite(self):
        target = self.local/"entry.py"
        digest = fixed.render(self.config, target)
        self.assertEqual(digest, fixed.fingerprint(self.config))
        node = ast.parse(target.read_text(encoding="utf-8"))
        assignment = next(n for n in node.body if isinstance(n, ast.Assign))
        self.assertEqual(json.loads(ast.literal_eval(assignment.value.args[0])), self.config)
        with self.assertRaises(FileExistsError):
            fixed.render(self.config, target)

    def test_no_writes_until_approved_and_policy_change_rejected(self):
        base, managed, downloads = fixed.roots(self.config, self.local)
        self.assertFalse(base.exists())
        with self.assertRaises(w.ValidationError):
            fixed.check_owned(self.config, self.local)
        self.assertFalse(base.exists())
        self.assertEqual(fixed.check_owned(self.config, self.local, create=True), (managed, downloads))
        self.assertFalse(managed.exists())
        self.assertEqual(fixed.check_owned(self.config, self.local), (managed, downloads))
        changed = copy.deepcopy(self.config)
        changed["pe_signer_sha256"] = "c"*64
        with self.assertRaises(w.ValidationError):
            fixed.check_owned(changed, self.local, create=True)

    def test_refuses_unowned_existing_root(self):
        base, _, _ = fixed.roots(self.config, self.local)
        base.mkdir(parents=True)
        canary = base/"unrelated.txt"
        canary.write_text("keep")
        with self.assertRaises(OSError):
            fixed.check_owned(self.config, self.local, create=True)
        self.assertEqual(canary.read_text(), "keep")

    def test_independent_policy_and_schema_required(self):
        for key in ("profile", "feed_policy", "pe_signer_sha256"):
            broken = copy.deepcopy(self.config)
            del broken[key]
            with self.assertRaises(w.ValidationError):
                fixed.validate(broken)
        broken = copy.deepcopy(self.config)
        broken["feed_policy"]["app_id"] = "different-app"
        with self.assertRaises(w.ValidationError):
            fixed.validate(broken)

if __name__ == "__main__":
    unittest.main()
