import hashlib
import json
from pathlib import Path
import tempfile
import subprocess
import sys
import unittest
from unittest.mock import patch
import zipfile
import windows_dist as w
import windows_update_core as core

EXAMPLE=Path(__file__).resolve().parents[1]/"templates/windows-distribution/app-dist.example.json"

class UpdateCoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)
        self.p=w.read_json(EXAMPLE)
        self.root=core.initialize(self.base/"managed",self.p)
        self.data=self.base/"user-data";self.data.mkdir()
        self.canary=self.data/"keep.txt";self.canary.write_bytes(b"keep")
    def pkg(self,ver,extra=None):
        p=dict(self.p,version=ver)
        archive=self.base/(ver+".zip")
        with zipfile.ZipFile(archive,"w") as z:
            z.writestr(p["exe"],ver.encode())
            if extra:z.writestr(*extra)
        raw=archive.read_bytes()
        manifest=dict(schema_version=1,app_id=p["app_id"],architecture=p["architecture"],channel=p["channel"],version=ver,filename=archive.name,size=len(raw),sha256=hashlib.sha256(raw).hexdigest())
        path=self.base/(ver+".json");path.write_text(json.dumps(manifest),encoding="utf-8")
        return p,path,archive,core.digest_file(path)
    def apply(self,ver,health=True,extra=None):
        p,m,z,d=self.pkg(ver,extra)
        return core.apply(self.root,p,m,z,trusted_manifest_sha256=d,confirm=True,health=lambda exe:health and exe.read_bytes()==ver.encode())
    def active(self):
        with core.launch_entry(self.root,self.p) as exe:return exe.read_bytes()
    def test_switch_rollback_high_water(self):
        self.apply("0.1.0");self.apply("0.2.0")
        self.assertEqual(self.active(),b"0.2.0")
        core.rollback(self.root,self.p,confirm=True)
        self.assertEqual(self.active(),b"0.1.0")
        with self.assertRaisesRegex(w.ValidationError,"high-water"):self.apply("0.1.5")
        self.assertEqual(self.canary.read_bytes(),b"keep")
    def test_independent_manifest_digest(self):
        p,m,z,d=self.pkg("0.1.0")
        with self.assertRaisesRegex(w.ValidationError,"trust digest"):
            core.apply(self.root,p,m,z,trusted_manifest_sha256="0"*64,confirm=True,health=lambda _:True)
        self.assertIsNone(core.state_read(self.root,p)["pending"])
    def test_failed_health_and_recovery(self):
        self.apply("0.1.0")
        with self.assertRaisesRegex(w.ValidationError,"Health"):self.apply("0.2.0",False)
        self.assertEqual(self.active(),b"0.1.0")
        self.assertIsNotNone(core.state_read(self.root,self.p)["pending"])
        with self.assertRaisesRegex(w.ValidationError,"Recover"):self.apply("0.3.0")
        core.recover(self.root,self.p,confirm=True)
        self.assertIsNone(core.state_read(self.root,self.p)["pending"])
        self.apply("0.2.0")
        self.assertEqual(self.active(),b"0.2.0")
        self.assertEqual(self.canary.read_bytes(),b"keep")
    def test_crash_after_promotion(self):
        self.apply("0.1.0")
        original=core.atomic_json
        def interrupted(path,obj):
            if path.name==core.STATE and obj.get("active")=="0.2.0" and obj.get("pending") is None:
                raise OSError("simulated termination before commit")
            original(path,obj)
        with patch.object(core,"atomic_json",side_effect=interrupted),self.assertRaises(OSError):self.apply("0.2.0")
        self.assertEqual(self.active(),b"0.1.0")
        self.assertTrue((self.root/"versions/0.2.0").is_dir())
        core.recover(self.root,self.p,confirm=True)
        self.assertFalse((self.root/"versions/0.2.0").exists())
        self.assertEqual(len(list((self.root/"staging").glob("orphan-*"))),1)
        self.apply("0.2.0")
        self.assertEqual(self.active(),b"0.2.0")
    def test_lock_excludes_update_while_running(self):
        self.apply("0.1.0")
        with core.launch_entry(self.root,self.p):
            with self.assertRaisesRegex(w.ValidationError,"busy"):self.apply("0.2.0")
        self.assertEqual(self.active(),b"0.1.0")
    def test_tampered_executable_blocks_launch(self):
        self.apply("0.1.0")
        (self.root/"versions/0.1.0"/self.p["exe"]).write_bytes(b"changed")
        with self.assertRaisesRegex(w.ValidationError,"changed"):self.active()
    def test_unexpected_file_blocks_launch(self):
        self.apply("0.1.0")
        (self.root/"versions/0.1.0/unknown.dll").write_bytes(b"unknown")
        with self.assertRaisesRegex(w.ValidationError,"unexpected"):self.active()
    def test_reserved_receipt_path(self):
        with self.assertRaisesRegex(w.ValidationError,"Reserved receipt"):self.apply("0.1.0",extra=("Receipt.JSON",b"fake"))
        self.assertIsNone(core.state_read(self.root,self.p)["pending"])
    def test_incompatible_identity_refused(self):
        with self.assertRaisesRegex(w.ValidationError,"identity"):
            with core.launch_entry(self.root,dict(self.p,data_schema=2)):pass
    def test_approval_required(self):
        p,m,z,d=self.pkg("0.1.0")
        with self.assertRaisesRegex(w.ValidationError,"approval"):
            core.apply(self.root,p,m,z,trusted_manifest_sha256=d,health=lambda _:True)
    def test_traversal_before_stage(self):
        with self.assertRaises(w.ValidationError):self.apply("0.1.0",extra=("../keep.txt",b"bad"))
        self.assertIsNone(core.state_read(self.root,self.p)["pending"])
        self.assertEqual(self.canary.read_bytes(),b"keep")

    def test_actual_process_exit_after_promotion_releases_lock(self):
        self.apply("0.1.0")
        p,m,z,d=self.pkg("0.2.0")
        profile=self.base/"target.json"
        profile.write_text(json.dumps(p),encoding="utf-8")
        child=r'''
import os,sys
from pathlib import Path
import windows_dist as w
import windows_update_core as core
root,profile,manifest,archive,digest=sys.argv[1:]
p=w.read_json(profile)
original=core.atomic_json
def interrupted(path,obj):
    if path.name==core.STATE and obj.get("active")==p["version"] and obj.get("pending") is None:
        os._exit(73)
    original(path,obj)
core.atomic_json=interrupted
core.apply(root,p,Path(manifest),Path(archive),trusted_manifest_sha256=digest,confirm=True,health=lambda _:True)
raise SystemExit(1)
'''
        result=subprocess.run([sys.executable,"-c",child,str(self.root),str(profile),str(m),str(z),d],cwd=Path(core.__file__).resolve().parent,timeout=30)
        self.assertEqual(result.returncode,73)
        self.assertEqual(self.active(),b"0.1.0")
        self.assertIsNotNone(core.state_read(self.root,p)["pending"])
        core.recover(self.root,p,confirm=True)
        self.assertEqual(self.active(),b"0.1.0")
        self.assertTrue(any((self.root/"staging").glob("orphan-*")))
        core.apply(self.root,p,m,z,trusted_manifest_sha256=d,confirm=True,health=lambda _:True)
        self.assertEqual(self.active(),b"0.2.0")
        self.assertEqual(self.canary.read_bytes(),b"keep")

    def test_explicit_recovery_upgrade_preserves_healthy_previous(self):
        self.apply("0.1.0");self.apply("0.2.0")
        damaged=self.root/"versions/0.2.0"/self.p["exe"]
        damaged.write_bytes(b"broken")
        with self.assertRaises(w.ValidationError):
            self.apply("0.3.0")
        p,m,z,d=self.pkg("0.3.0")
        with self.assertRaisesRegex(w.ValidationError,"Health"):
            core.apply(self.root,p,m,z,trusted_manifest_sha256=d,confirm=True,
                       health=lambda _:False,recovery_upgrade=True)
        with self.assertRaises(w.ValidationError):
            self.active()
        core.recover(self.root,p,confirm=True,recovery_upgrade=True)
        state=core.apply(self.root,p,m,z,trusted_manifest_sha256=d,confirm=True,
                         health=lambda _:True,recovery_upgrade=True)
        self.assertEqual(state["previous"],"0.1.0")
        self.assertEqual(state["high_water"],"0.3.0")
        self.assertEqual(damaged.read_bytes(),b"broken")
        self.assertEqual(self.active(),b"0.3.0")
        core.rollback(self.root,p,confirm=True)
        self.assertEqual(self.active(),b"0.1.0")
        self.assertEqual(self.canary.read_bytes(),b"keep")

    def test_recovery_upgrade_refuses_unknown_or_missing_receipt(self):
        self.apply("0.1.0")
        folder=self.root/"versions/0.1.0"
        unknown=folder/"unknown.dll"
        unknown.write_bytes(b"keep")
        p,m,z,d=self.pkg("0.2.0")
        def apply():
            return core.apply(self.root,p,m,z,trusted_manifest_sha256=d,confirm=True,
                              health=lambda _:True,recovery_upgrade=True)
        with self.assertRaisesRegex(w.ValidationError,"Unknown"):
            apply()
        self.assertEqual(unknown.read_bytes(),b"keep")
        unknown.unlink()
        (folder/"receipt.json").unlink()
        with self.assertRaises(OSError):
            apply()
        self.assertIsNone(core.state_read(self.root,p)["pending"])

    def test_recovery_upgrade_without_healthy_previous(self):
        self.apply("0.1.0")
        (self.root/"versions/0.1.0"/self.p["exe"]).unlink()
        p,m,z,d=self.pkg("0.2.0")
        state=core.apply(self.root,p,m,z,trusted_manifest_sha256=d,confirm=True,
                         health=lambda _:True,recovery_upgrade=True)
        self.assertIsNone(state["previous"])
        self.assertEqual(self.active(),b"0.2.0")
        with self.assertRaises(w.ValidationError):
            core.rollback(self.root,p,confirm=True)

    def test_mirrored_state_explicit_repair_and_high_water(self):
        self.root=core.initialize(self.base/"mirrored",self.p,mirrored=True)
        self.apply("0.1.0");self.apply("0.2.0")
        core.rollback(self.root,self.p,confirm=True)
        state=core.state_read(self.root,self.p)
        (self.root/core.STATE).write_bytes(b"corrupt json")
        with self.assertRaises(ValueError): self.active()
        with self.assertRaises(w.ValidationError): core.recover_state(self.root,self.p)
        self.assertEqual(core.recover_state(self.root,self.p,confirm=True),state)
        self.assertEqual(self.active(),b"0.1.0")
        (self.root/core.STATE).unlink()
        self.assertEqual(core.recover_state(self.root,self.p,confirm=True),state)
        self.assertEqual(state["high_water"],"0.2.0")
        with self.assertRaisesRegex(w.ValidationError,"high-water"): self.apply("0.1.5")

    def test_mirror_crash_after_new_version_recorded(self):
        self.root=core.initialize(self.base/"mirrored",self.p,mirrored=True)
        self.apply("0.1.0")
        original=core.atomic_json
        def interrupted(path,obj):
            if path.name==core.STATE and obj.get("active")=="0.2.0" and obj.get("pending") is None:
                raise OSError("interrupted between mirror and primary")
            original(path,obj)
        with patch.object(core,"atomic_json",side_effect=interrupted),self.assertRaises(OSError):
            self.apply("0.2.0")
        with self.assertRaisesRegex(w.ValidationError,"disagree"): self.active()
        state=core.recover_state(self.root,self.p,confirm=True)
        self.assertEqual(state["high_water"],"0.2.0")
        self.assertEqual(state["previous"],"0.1.0")
        self.assertEqual(self.active(),b"0.2.0")

    def test_stale_or_missing_mirror_refused(self):
        self.root=core.initialize(self.base/"mirrored",self.p,mirrored=True)
        self.apply("0.1.0")
        old=(self.root/core.STATE_MIRROR).read_bytes()
        self.apply("0.2.0")
        (self.root/core.STATE_MIRROR).write_bytes(old)
        with self.assertRaisesRegex(w.ValidationError,"lower"):
            core.recover_state(self.root,self.p,confirm=True)
        (self.root/core.STATE).unlink()
        with self.assertRaisesRegex(w.ValidationError,"exceeds"):
            core.recover_state(self.root,self.p,confirm=True)
        self.assertFalse((self.root/core.STATE).exists())
        (self.root/core.STATE_MIRROR).unlink()
        with self.assertRaisesRegex(w.ValidationError,"Incomplete"):
            core.recover_state(self.root,self.p,confirm=True)
        (self.root/core.MIRROR_MARKER).unlink()
        with self.assertRaisesRegex(w.ValidationError,"Incomplete"):
            core.recover_state(self.root,self.p,confirm=True)

    def test_legacy_root_state_recovery_refused(self):
        self.apply("0.1.0")
        with self.assertRaisesRegex(w.ValidationError,"No recorded"):
            core.recover_state(self.root,self.p,confirm=True)

    def test_mirror_required_even_if_both_recovery_files_disappear(self):
        self.root=core.initialize(self.base/"mirrored",self.p,mirrored=True)
        self.apply("0.1.0")
        self.assertNotEqual(w.read_json(self.root/core.MARKER),core.identity(self.p))
        (self.root/core.STATE_MIRROR).unlink()
        (self.root/core.MIRROR_MARKER).unlink()
        with self.assertRaisesRegex(w.ValidationError,"Incomplete"):
            self.active()
        self.assertEqual((self.root/"versions/0.1.0"/self.p["exe"]).read_bytes(),b"0.1.0")
