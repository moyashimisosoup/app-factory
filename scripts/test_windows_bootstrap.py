import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import build_windows_package as package
import windows_dist as w
import windows_update_core as core
import windows_update_worker as worker

EXAMPLE=Path(__file__).resolve().parents[1]/"templates/windows-distribution/app-dist.example.json"

class BootstrapTests(unittest.TestCase):
    def test_bootstrap_and_reinstall_does_not_reset(self):
        p=dict(w.read_json(EXAMPLE),version="0.1.0")
        with tempfile.TemporaryDirectory() as t:
            base=Path(t)
            def build(ver):
                profile=dict(p,version=ver)
                src=base/("src-"+ver);src.mkdir();(src/p["exe"]).write_bytes(ver.encode())
                out=base/("out-"+ver);package.build(profile,src,[p["exe"]],out)
                m=out/"manifest.json";return profile,m,out/w.read_json(m)["filename"],core.digest_file(m)
            a=build("0.1.0");b=build("0.2.0")
            root=base/"app"/"managed"
            with patch.object(worker,"smoke",return_value=True):
                result=worker.bootstrap(root,a[0],*a[1:],confirm=True)
                self.assertEqual(result["active"],"0.1.0")
                core.apply(root,b[0],b[1],b[2],trusted_manifest_sha256=b[3],confirm=True,health=lambda _:True)
                result=worker.bootstrap(root,a[0],*a[1:],confirm=True)
                self.assertEqual(result["active"],"0.2.0")
                self.assertEqual(result["previous"],"0.1.0")
    def test_untrusted_bootstrap_does_not_create_root(self):
        p=w.read_json(EXAMPLE)
        with tempfile.TemporaryDirectory() as t:
            base=Path(t);m=base/"manifest.json";m.write_text("{}",encoding="utf-8")
            root=base/"app"/"managed"
            with self.assertRaises(w.ValidationError):
                worker.bootstrap(root,p,m,base/"not-present.zip","0"*64,confirm=True)
            self.assertFalse(root.parent.exists())
