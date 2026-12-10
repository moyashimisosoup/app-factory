import hashlib
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch
import build_windows_package as package
import derive_windows_bootstrap_policy as bridge
import windows_release_review as review
import windows_dist as w

CONFIG=Path(__file__).resolve().parents[1]/"templates/windows-distribution/fixed-setup.example.json"

class ReleaseReviewTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        self.config=w.read_json(CONFIG)
        p=self.config["profile"]
        src=root/"build"
        src.mkdir()
        (src/p["exe"]).write_bytes(b"MZfictional")
        self.folder=root/"final"
        package.build(p,src,[p["exe"]],self.folder)
        (self.folder/"manifest.p7s").write_bytes(b"synthetic, not real CMS")
        for name in review.names(self.config):
            if name.endswith(".exe"):
                (self.folder/name).write_bytes(b"MZfictional "+name.encode())
        self.bp=bridge.derive(self.config,self.folder/(p["app_id"]+"-controller-Setup.exe"),
                              self.config["pe_signer_sha256"])
        self.reviewed=review.snapshot(self.folder,review.names(self.config))

    def verify(self):
        return review.verify(self.config,self.bp,self.folder,self.reviewed)

    def test_mock_gates_order_and_no_authority(self):
        def cms(m,s,pin):
            self.assertEqual(pin,self.config["feed_policy"]["manifest_signer_sha256"])
            return hashlib.sha256(m.read_bytes()).hexdigest()
        def pe(folder,entry,pin):
            self.assertEqual((folder/entry).read_bytes(),b"MZfictional")
            self.assertEqual(pin,self.config["pe_signer_sha256"])
            return True
        with patch.object(review.signed,"verify_cms",side_effect=cms) as cm, \
             patch.object(review.runtime,"run_gate",return_value=SimpleNamespace(returncode=0)) as gate, \
             patch.object(review.install,"verify_pe_tree",side_effect=pe) as payload:
            r=self.verify()
            self.assertEqual(cm.call_count,1)
            self.assertEqual(gate.call_count,1)
            self.assertEqual(payload.call_count,1)
        self.assertFalse(r["publication_authorized"])
        self.assertFalse(r["production_eligible"])
        self.assertFalse(r["embedded_policy_verified"])
        self.assertEqual(review.snapshot(self.folder,review.names(self.config)),self.reviewed)

    def test_changed_bytes_rejected_before_gates(self):
        (self.folder/"AF-Online.exe").write_bytes(b"changed")
        with patch.object(review.signed,"verify_cms") as cm:
            with self.assertRaises(w.ValidationError):
                self.verify()
            cm.assert_not_called()

    def test_outer_gate_rejects_before_payload_inspection(self):
        with patch.object(review.signed,"verify_cms",return_value=self.reviewed["manifest.json"]["sha256"]), \
             patch.object(review.runtime,"run_gate",return_value=SimpleNamespace(returncode=1)), \
             patch.object(review.install,"verify_pe_tree") as pe:
            with self.assertRaises(w.ValidationError):
                self.verify()
            pe.assert_not_called()

    def test_wrong_bootstrap_anchor_refused(self):
        self.bp["sha256"]="0"*64
        with patch.object(review.signed,"verify_cms") as cm:
            with self.assertRaises(w.ValidationError):
                self.verify()
            cm.assert_not_called()

if __name__=="__main__":
    unittest.main()
