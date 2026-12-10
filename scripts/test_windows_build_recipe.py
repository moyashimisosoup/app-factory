import copy
import hashlib
from pathlib import Path
import tempfile
import unittest
import derive_windows_bootstrap_policy as bridge
import windows_dist as w

CONFIG=Path(__file__).resolve().parents[1]/"templates/windows-distribution/fixed-setup.example.json"

class BuildBridgeTests(unittest.TestCase):
    def test_exact_final_bytes_and_identity(self):
        c=w.read_json(CONFIG)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/(c["profile"]["app_id"]+"-controller-Setup.exe")
            p.write_bytes(b"reviewed fixture")
            b=bridge.derive(c,p,"a"*64)
            self.assertEqual(b["sha256"],hashlib.sha256(p.read_bytes()).hexdigest())
            self.assertEqual(b["size"],p.stat().st_size)
            self.assertEqual(b["repo"],c["feed_policy"]["repo"])
            self.assertEqual(b["tag"],"setup-v"+c["profile"]["version"]+"-preview")
            p.write_bytes(b"changed final bytes")
            self.assertNotEqual(bridge.derive(c,p,"a"*64)["sha256"],b["sha256"])
            with self.assertRaises(w.ValidationError):
                bridge.derive(c,p,"bad")
            wrong=p.with_name("wrong.exe")
            wrong.write_bytes(b"fixture")
            with self.assertRaises(w.ValidationError):
                bridge.derive(c,wrong,"a"*64)

if __name__=="__main__":
    unittest.main()
