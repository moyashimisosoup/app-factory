import copy
import hashlib
import json
from pathlib import Path
import stat
import tempfile
import unittest
import zipfile
import windows_dist as w

EXAMPLE = Path(__file__).resolve().parents[1] / "templates/windows-distribution/app-dist.example.json"

class DistributionTests(unittest.TestCase):
    def setUp(self):
        self.p = w.read_json(EXAMPLE)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.archive = Path(self.tmp.name) / "sample-desktop-update.zip"

    def pack(self, entries=None):
        with zipfile.ZipFile(self.archive, "w", compression=zipfile.ZIP_DEFLATED) as z:
            for path, data in entries if entries is not None else [("Sample.exe", b"fictional-not-executable"), ("assets/icon.txt", b"fixture")]:
                # Preserve literal unsafe archive names even on Windows, where ZipInfo normalizes separators.
                if isinstance(path, str) and "\\" in path:
                    entry = zipfile.ZipInfo(path)
                    entry.filename = path
                    z.writestr(entry, data)
                else:
                    z.writestr(path, data)
        raw = self.archive.read_bytes()
        return dict(schema_version=1, app_id=self.p["app_id"], architecture="x64",
                    channel="preview", version=self.p["version"], filename=self.archive.name,
                    size=len(raw), sha256=hashlib.sha256(raw).hexdigest())

    def inspect(self, m, current="0.1.0"):
        return w.inspect_package(self.p, m, self.archive, current)

    def test_plan(self):
        result = w.plan(self.p)
        self.assertEqual(result["pe_version"], "0.2.0.0")
        self.assertEqual(len(set(result["paths"].values())), 3)
        self.assertEqual(result["status"], "prototype-only")
        self.assertEqual(result["paths"]["managed_versions"],result["managed_root"]+"\\\\versions")

    def test_profile_rejects(self):
        for key, bad in [("app_id","../other"),("app_id","a/b"),("app_id","com1"),("exe","CON.exe"),
                         ("exe","../a.exe"),("exe","a.exe "),("architecture","arm64"),
                         ("installer_guid","bad"),("version","0.2.0-preview"),
                         ("version","65536.1.1"),("startup_default",True),
                         ("desktop_default",1),("signing_policy","signed"),
                         ("distribution_source","https://example.invalid"),
                         ("data_schema",True),("channel","stable"),
                         ("update_adapter","run-command"),("rollback_policy","ignore")]:
            with self.subTest(key=key, bad=bad), self.assertRaises(w.ValidationError):
                w.validate_profile(dict(self.p, **{key:bad}))

    def test_unknown_secret_field(self):
        with self.assertRaises(w.ValidationError):
            w.validate_profile(dict(self.p, token="fixture-only"))

    def test_duplicate_json(self):
        p = Path(self.tmp.name)/"bad.json"
        p.write_text('{"a":1,"a":2}', encoding="utf-8")
        with self.assertRaises(w.ValidationError):
            w.read_json(p)

    def test_valid_integrity_only(self):
        result = self.inspect(self.pack())
        self.assertEqual(result["files"], 2)
        self.assertFalse(result["authenticity_verified"])
        self.assertFalse(result["installation_authorized"])

    def test_manifest_mismatch(self):
        m = self.pack()
        for key, bad in [("app_id","other-app"),("architecture","arm64"),("channel","stable"),
                         ("version","0.3.0"),("filename","other.zip"),("sha256","0"*64),
                         ("size",m["size"]+1),("schema_version",True)]:
            with self.subTest(key=key), self.assertRaises(w.ValidationError):
                self.inspect(dict(m, **{key:bad}))

    def test_downgrade(self):
        m = self.pack()
        for current in ("0.2.0","0.3.0"):
            with self.assertRaises(w.ValidationError):
                self.inspect(m,current)

    def test_tampered(self):
        m = self.pack()
        self.archive.write_bytes(self.archive.read_bytes()+b"bad")
        with self.assertRaises(w.ValidationError):
            self.inspect(m)

    def test_unsafe_paths(self):
        for name in ("../outside","/abs","C:/bad","a\\b","a/../b","a//b","a/CON.txt",
                     "a/NUL","a/CON .txt","a/hi.txt.","a/hi.txt ","a/file:stream","a/\u65e5.txt"):
            with self.subTest(name=name), self.assertRaises(w.ValidationError):
                self.inspect(self.pack([("Sample.exe",b"fake"),(name,b"bad")]))

    def test_case_collision(self):
        with self.assertRaises(w.ValidationError):
            self.inspect(self.pack([("Sample.exe",b"fake"),("sample.EXE",b"bad")]))

    def test_parent_case_collision(self):
        with self.assertRaises(w.ValidationError):
            self.inspect(self.pack([("Sample.exe",b"fake"),("Assets/a.txt",b"a"),("assets/b.txt",b"b")]))

    def test_file_directory_collision(self):
        with self.assertRaises(w.ValidationError):
            self.inspect(self.pack([("Sample.exe",b"fake"),("asset",b"a"),("asset/b",b"b")]))

    def test_missing_exe(self):
        with self.assertRaises(w.ValidationError):
            self.inspect(self.pack([("Other.exe",b"fake")]))

    def test_empty_exe(self):
        with self.assertRaises(w.ValidationError):
            self.inspect(self.pack([("Sample.exe",b"")]))

    def test_symlink(self):
        link = zipfile.ZipInfo("link.txt")
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        with self.assertRaises(w.ValidationError):
            self.inspect(self.pack([("Sample.exe",b"fake"),(link,b"outside")]))

    def test_expansion_limit(self):
        from unittest.mock import patch
        m = self.pack([("Sample.exe",b"1234567890")])
        with patch.object(w,"MAX_UNPACKED",5), self.assertRaises(w.ValidationError):
            self.inspect(m)

    def test_no_extraction_or_data_mutation(self):
        canary = Path(self.tmp.name)/"data.txt"
        canary.write_bytes(b"fictional-user-data")
        m = self.pack()
        before = sorted(p.name for p in Path(self.tmp.name).iterdir())
        self.inspect(m)
        self.assertEqual(before, sorted(p.name for p in Path(self.tmp.name).iterdir()))
        self.assertEqual(canary.read_bytes(), b"fictional-user-data")

if __name__ == "__main__":
    unittest.main()
