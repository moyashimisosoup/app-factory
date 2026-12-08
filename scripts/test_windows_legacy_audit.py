import hashlib
from pathlib import Path
import tempfile
import unittest
import zipfile
import windows_dist as w
import windows_legacy_audit as audit

class LegacyAuditTests(unittest.TestCase):
    def inspect(self,app,entries):
        with tempfile.TemporaryDirectory() as t:
            c=audit.CONTRACTS[app];p=Path(t)/c["asset"]
            with zipfile.ZipFile(p,"w") as z:
                for n,b in entries:z.writestr(n,b)
            raw=p.read_bytes();digest=hashlib.sha256(raw).hexdigest()
            return audit.inspect(app,p,(digest+"  "+p.name+"\n").encode(),digest,len(raw))
    def test_komu_contract(self):
        names=audit.CONTRACTS["komu-desk"]["required"]
        report=self.inspect("komu-desk",[(n,b"fictional") for n in names]+[("ja/KomuDesk.resources.dll",b"data")])
        self.assertEqual(report["files"],4)
        self.assertFalse(report["installation_authorized"])
    def test_pdfworks_contract(self):
        report=self.inspect("pdf-works",[("PDFWorks.exe",b"exe"),("_internal/PySide6/Qt6Core.dll",b"dll"),("_internal/asset_日本語.txt",b"fixture")])
        self.assertEqual(report["files"],3)
        self.assertFalse(report["authenticity_verified"])
    def test_pdfworks_rejects_wrong_layout_or_private_files(self):
        for bad in ("unrelated.exe","_internal/notes.pdf","_internal/../x","_internal/CON.txt","_internal/file. ","_internal/secret.pfx"):
            with self.subTest(bad=bad),self.assertRaises(w.ValidationError):
                self.inspect("pdf-works",[("PDFWorks.exe",b"exe"),("_internal/core.dll",b"dll"),(bad,b"bad")])
    def test_komu_rejects_private_paths(self):
        names=audit.CONTRACTS["komu-desk"]["required"]
        for bad in ("PrivateData/a.txt","roster.bin.previous","data.json","extra.ps1","../x"):
            with self.subTest(bad=bad),self.assertRaises(w.ValidationError):
                self.inspect("komu-desk",[(n,b"exe") for n in names]+[(bad,b"bad")])
    def test_case_collisions_and_file_directory_conflict(self):
        for extra in [("_internal/CORE.dll",b"bad"),("_INTERNAL/other.dll",b"bad"),("_internal/core.dll/child",b"bad")]:
            with self.subTest(extra=extra),self.assertRaises(w.ValidationError):
                self.inspect("pdf-works",[("PDFWorks.exe",b"exe"),("_internal/core.dll",b"dll"),extra])
    def test_checksum_contract(self):
        digest="a"*64
        self.assertEqual(audit.checksum((digest+" *file.zip\n").encode(),"file.zip"),digest)
        for bad in [digest+" file2.zip",digest+" file.zip\n"+digest+" other.zip"]:
            with self.assertRaises(w.ValidationError):audit.checksum(bad.encode(),"file.zip")
