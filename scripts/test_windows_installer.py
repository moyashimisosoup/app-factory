import tempfile
import unittest
from pathlib import Path
import windows_dist as w
import render_windows_installer as r

EXAMPLE=Path(__file__).resolve().parents[1]/"templates/windows-distribution/app-dist.example.json"

class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.p=w.read_json(EXAMPLE)
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out=Path(self.tmp.name)/"generated.iss"
    def test_render_profile(self):
        r.render(self.p,self.out)
        txt=self.out.read_text(encoding="utf-8-sig")
        for value in ("PrivilegesRequired=lowest","Japanese.isl","Flags: unchecked",
                      self.p["installer_guid"],self.p["exe"],"HKCU","PrepareToInstall"):
            self.assertIn(value,txt)
        self.assertNotIn("@@",txt)
        self.assertNotIn("AFUninstallPath",txt)
        self.assertIn("  end;\n\nend;\nprocedure InitializeUninstallProgressForm;",txt)
    def test_no_overwrite(self):
        self.out.write_bytes(b"unrelated")
        with self.assertRaises(FileExistsError): r.render(self.p,self.out)
        self.assertEqual(self.out.read_bytes(),b"unrelated")
    def test_reject_unsafe_metadata_and_production(self):
        for p in (dict(self.p,display_name="Bad #directive"),dict(self.p,publisher="Bad;comment"),
                  dict(self.p,update_adapter="existing"),dict(self.p,signing_policy="signed")):
            with self.subTest(p=p),self.assertRaises(w.ValidationError): r.render(p,self.out)
            self.assertFalse(self.out.exists())
    def test_desktop_opt_out(self):
        r.render(dict(self.p,desktop_default=False),self.out)
        self.assertIn('Name: "desktopicon"; Description: "{cm:Desktop}"; Flags: unchecked',
                      self.out.read_text(encoding="utf-8-sig"))
