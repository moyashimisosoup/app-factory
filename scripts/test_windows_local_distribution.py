import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import windows_local_distribution as d
import windows_dist as w

EXAMPLE=Path(__file__).resolve().parents[1]/"templates/windows-distribution/fixed-setup.example.json"

class LocalDistributionTests(unittest.TestCase):
    def test_prepare_cli_and_pin_identity(self):
        c=w.read_json(EXAMPLE)
        c["pe_signer_sha256"]=c["feed_policy"]["manifest_signer_sha256"]
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            cfg=root/"config.json"
            cfg.write_text(json.dumps(c),encoding="utf-8")
            build=root/"build"
            build.mkdir()
            exe=build/c["profile"]["exe"]
            exe.write_bytes(b"fictional test bytes")
            plan=root/"plan.json"
            plan.write_text(json.dumps(dict(app_id=c["profile"]["app_id"],version=c["profile"]["version"],
                            files=[dict(name=exe.name,sha256=hashlib.sha256(exe.read_bytes()).hexdigest())])),encoding="utf-8")
            profile=root/"profile.json"
            guid="bc8fcd91-157f-45f4-9140-a92436d34003"
            args=["prepare",str(cfg),c["pe_signer_sha256"],guid,str(plan),str(build),str(profile)]
            with patch("sys.argv",["fixture",*args]):
                d.main()
            self.assertEqual(w.read_json(profile),c["profile"])
            with self.assertRaises(w.ValidationError):
                d.preflight(c,"b"*64,guid,plan,build)
            with self.assertRaises(w.ValidationError):
                d.preflight(c,c["pe_signer_sha256"],c["profile"]["installer_guid"],plan,build)
            bad=copy.deepcopy(c)
            bad["profile"]["update_adapter"]="existing"
            with self.assertRaises(w.ValidationError):
                d.preflight(bad,c["pe_signer_sha256"],guid,plan,build)

if __name__=="__main__":
    unittest.main()
