import copy
from pathlib import Path
import tempfile
import unittest
import render_windows_bootstrap as b
import windows_dist as w

class BootstrapRenderTests(unittest.TestCase):
    def setUp(self):
        self.c=dict(schema_version=1,app_id="sample-fixed-setup",display_name="架空アプリ",
                    owner="example-owner",repo="example-app",tag="setup-v0.2.0-preview",
                    asset="sample-fixed-setup-controller-Setup.exe",size=100,
                    sha256="a"*64,signer_sha256="b"*64)

    def test_reviewed_fixed_constants(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"setup.cs"
            b.render(self.c,p)
            s=p.read_text(encoding="utf-8-sig")
            self.assertIn("https://github.com/example-owner/example-app/releases/download/setup-v0.2.0-preview/",s)
            self.assertIn('Hash="'+"a"*64+'"',s)
            self.assertNotIn("@@URL@@",s)
            self.assertIn("SignatureValid",s)
            with self.assertRaises(FileExistsError):
                b.render(self.c,p)

    def test_invalid_policy(self):
        for k,v in [("repo","../bad"),("tag","latest"),("asset","bad.exe"),
                    ("size",b.MAX_BYTES+1),("size",True),("sha256","bad"),
                    ("signer_sha256","bad"),("display_name","bad\nname")]:
            c=copy.deepcopy(self.c); c[k]=v
            with self.subTest(k=k), self.assertRaises(w.ValidationError):
                b.validate(c)

if __name__=="__main__":
    unittest.main()
