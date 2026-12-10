import hashlib
from pathlib import Path
import tempfile
import unittest
import render_windows_registration as registration
import windows_dist as w

CONFIG=Path(__file__).resolve().parents[1]/"templates/windows-distribution/fixed-setup.example.json"
GUID="c4d413fc-c1a8-4e0c-a648-5dfbc76b514e"

class RegistrationTests(unittest.TestCase):
    def test_render_and_exact_hash(self):
        c=w.read_json(CONFIG)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            payload=root/registration.EXE
            payload.write_bytes(b"fictional controller")
            digest=hashlib.sha256(payload.read_bytes()).hexdigest()
            out=root/"wrapper.iss"
            with self.assertRaises(w.ValidationError):
                registration.render(c,GUID,payload,"0"*64,out)
            self.assertFalse(out.exists())
            p=registration.render(c,GUID,payload,digest,out)
            s=out.read_text(encoding="utf-8-sig")
            self.assertNotEqual(p["app_id"],c["profile"]["app_id"])
            self.assertIn('Parameters: "--launch"',s)
            self.assertIn("Update.lnk",s)
            self.assertIn("InitializeUninstall()",s)
            self.assertIn(digest,s)
            self.assertNotIn('Tasks: startup',s)
            self.assertNotIn("GetPackedVersion(Target",s)
            with self.assertRaises(FileExistsError):
                registration.render(c,GUID,payload,digest,out)
            with self.assertRaises(w.ValidationError):
                registration.wrapper_profile(c,c["profile"]["installer_guid"])

if __name__=="__main__":
    unittest.main()
