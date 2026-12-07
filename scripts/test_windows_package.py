import tempfile
import unittest
from pathlib import Path
import zipfile
import windows_dist as w
import build_windows_package as pack

EXAMPLE=Path(__file__).resolve().parents[1]/"templates/windows-distribution/app-dist.example.json"
class PackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)
        self.root=self.base/"build"
        self.root.mkdir()
        self.p=w.read_json(EXAMPLE)
        (self.root/self.p["exe"]).write_bytes(b"fictional exe")
        (self.root/"assets").mkdir()
        (self.root/"assets"/"icon.txt").write_bytes(b"fictional asset")
        (self.root/"secrets.json").write_bytes(b"fictional private")
        self.out=self.base/"out"
    def test_explicit_allowlist_and_manifest(self):
        result=pack.build(self.p,self.root,[self.p["exe"],"assets/icon.txt"],self.out)
        self.assertFalse(result["publication_authorized"])
        self.assertFalse(result["inspection"]["authenticity_verified"])
        self.assertFalse(result["inspection"]["installation_authorized"])
        m=w.read_json(self.out/"manifest.json")
        with zipfile.ZipFile(self.out/m["filename"]) as z:
            self.assertEqual(set(z.namelist()),{self.p["exe"],"assets/icon.txt"})
        self.assertEqual(w.inspect_package(self.p,m,self.out/m["filename"],"0.1.0")["files"],2)
        self.assertEqual((self.root/"secrets.json").read_bytes(),b"fictional private")
    def test_refuse_sensitive_or_unsafe_paths(self):
        for names in ([self.p["exe"],"secrets.json"],[self.p["exe"],"../outside"],
                      [self.p["exe"],"C:/bad"],[self.p["exe"],"Sample.EXE"],
                      [self.p["exe"],"assets/missing.txt"],["assets/icon.txt"]):
            with self.subTest(names=names),self.assertRaises((ValueError,OSError)):
                pack.build(self.p,self.root,names,self.out)
            self.assertFalse(self.out.exists())
    def test_existing_output_refused(self):
        self.out.mkdir()
        marker=self.out/"keep.txt"
        marker.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            pack.build(self.p,self.root,[self.p["exe"]],self.out)
        self.assertEqual(marker.read_bytes(),b"keep")
    def test_output_in_build_refused(self):
        with self.assertRaises(w.ValidationError): pack.build(self.p,self.root,[self.p["exe"]],self.root/"out")
    def test_repeatable_payload_and_manifest(self):
        a=pack.build(self.p,self.root,[self.p["exe"],"assets/icon.txt"],self.out)["manifest"]
        b=pack.build(self.p,self.root,["assets/icon.txt",self.p["exe"]],self.base/"out2")["manifest"]
        self.assertEqual(a,b)
