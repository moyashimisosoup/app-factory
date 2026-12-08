import hashlib
from pathlib import Path
import tempfile
import unittest
import zipfile
import windows_dist as w
import windows_lifecycle as lifecycle

EXAMPLE=Path(__file__).resolve().parents[1]/"templates/windows-distribution/app-dist.example.json"

class Lifecycle(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)
        self.p=w.read_json(EXAMPLE)
        self.root=lifecycle.initialize(self.base/"fixture",self.p)
        self.canary=self.root/"data"/"fictional.txt"
        self.canary.write_bytes(b"fictional user data")
        self.outside=self.base/"unrelated.txt"
        self.outside.write_bytes(b"unrelated")
    def package(self,version,extra=None):
        p=dict(self.p,version=version)
        path=self.base/(version+"-update.zip")
        with zipfile.ZipFile(path,"w") as z:
            z.writestr(p["exe"],version.encode())
            if extra: z.writestr(*extra)
        raw=path.read_bytes()
        return p,dict(schema_version=1,app_id=p["app_id"],architecture=p["architecture"],channel=p["channel"],version=version,filename=path.name,size=len(raw),sha256=hashlib.sha256(raw).hexdigest()),path
    def stage(self,version,health=True,extra=None):
        p,m,path=self.package(version,extra)
        return lifecycle.stage(self.root,p,m,path,confirm=True,health=lambda d:health and (d/p["exe"]).read_bytes()==version.encode())
    def assert_canaries(self):
        self.assertEqual(self.canary.read_bytes(),b"fictional user data")
        self.assertEqual(self.outside.read_bytes(),b"unrelated")
    def test_a_b_rollback_preserves_data(self):
        self.assertEqual(self.stage("0.1.0")["active"],"0.1.0")
        state=self.stage("0.2.0")
        self.assertEqual((state["active"],state["previous"]),("0.2.0","0.1.0"))
        self.assertEqual(lifecycle.rollback(self.root,self.p,confirm=True)["active"],"0.1.0")
        self.assertTrue((self.root/"versions"/"0.2.0"/self.p["exe"]).is_file())
        self.assert_canaries()
    def test_health_failure_leaves_active(self):
        self.stage("0.1.0")
        with self.assertRaisesRegex(w.ValidationError,"health"):
            self.stage("0.2.0",False)
        self.assertEqual(lifecycle.read_state(self.root,self.p)["active"],"0.1.0")
        self.assert_canaries()
    def test_tamper_never_stages(self):
        self.stage("0.1.0")
        p,m,path=self.package("0.2.0")
        path.write_bytes(path.read_bytes()+b"changed")
        with self.assertRaises(w.ValidationError): lifecycle.stage(self.root,p,m,path,confirm=True,health=lambda d:True)
        self.assertFalse((self.root/"versions"/"0.2.0").exists())
        self.assert_canaries()
    def test_traversal_never_stages(self):
        with self.assertRaises(w.ValidationError): self.stage("0.1.0",extra=("../unrelated.txt",b"bad"))
        self.assertFalse((self.root/"versions"/"0.1.0").exists())
        self.assert_canaries()
    def test_existing_version_refused(self):
        self.stage("0.1.0")
        with self.assertRaises(w.ValidationError): self.stage("0.1.0")
        self.assert_canaries()
    def test_unmarked_root_refused(self):
        p,m,path=self.package("0.1.0")
        with self.assertRaises(w.ValidationError): lifecycle.stage(self.base,p,m,path,confirm=True,health=lambda d:True)
        self.assert_canaries()
    def test_explicit_confirmation_and_schema(self):
        p,m,path=self.package("0.1.0")
        with self.assertRaises(w.ValidationError): lifecycle.stage(self.root,p,m,path,health=lambda d:True)
        with self.assertRaises(w.ValidationError): lifecycle.stage(self.root,dict(p,data_schema=2),m,path,confirm=True,health=lambda d:True)
        with self.assertRaises(w.ValidationError): lifecycle.stage(self.root,dict(p,rollback_policy="backup-required"),m,path,confirm=True,health=lambda d:True)
        self.assert_canaries()
