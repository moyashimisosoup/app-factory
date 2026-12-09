import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import subprocess
import build_windows_package as package
import windows_dist as w
import windows_signed_feed as s
import windows_public_feed as feed

EXAMPLE = Path(__file__).resolve().parents[1] / "templates/windows-distribution/app-dist.example.json"


class SignedFeedTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.p = w.read_json(EXAMPLE)
        self.policy = {"schema_version": 1, "owner": "example-owner", "repo": "sample-app",
                       "app_id": self.p["app_id"], "architecture": "x64", "channel": "preview",
                       "manifest_signer_sha256": "a"*64, "minimum_version": "0.1.0"}
        src = self.root / "build"
        src.mkdir()
        (src / self.p["exe"]).write_bytes(b"fictional")
        source = self.root / "source"
        package.build(self.p, src, [self.p["exe"]], source)
        self.files = {p.name: p.read_bytes() for p in source.iterdir()}
        self.files["manifest.p7s"] = b"fictional signature; not a trusted CMS"
        self.md = hashlib.sha256(self.files["manifest.json"]).hexdigest()
        self.events = []
        self.out = self.root / "download"

    def release(self):
        return {"tag_name": "v"+self.p["version"]+"-preview", "draft": False,
                "prerelease": True, "assets": [
                    {"name": name, "size": len(raw), "state": "uploaded",
                     "digest": "sha256:"+hashlib.sha256(raw).hexdigest()}
                    for name, raw in self.files.items()]}

    def stream(self, url, hosts, max_bytes, **kw):
        name = url.rsplit("/", 1)[-1]
        self.events.append(name)
        raw = self.files[name]
        self.assertEqual(hashlib.sha256(raw).hexdigest(), kw["expected_sha"])
        self.assertEqual(len(raw), kw["expected_size"])
        kw["destination"].write_bytes(raw)

    def verifier(self, manifest, signature, pin):
        self.events.append("verify")
        self.assertEqual(pin, self.policy["manifest_signer_sha256"])
        self.assertEqual(signature.read_bytes(), self.files["manifest.p7s"])
        return hashlib.sha256(manifest.read_bytes()).hexdigest()

    def download(self, **kwargs):
        return s.download(self.p, self.policy, kwargs.pop("current_version", "0.1.0"),
                          self.out, **kwargs)

    def test_order_and_no_install_authorization(self):
        with patch.object(feed, "api", return_value=self.release()), patch.object(feed, "stream", side_effect=self.stream), patch.object(s, "verify_cms", side_effect=self.verifier):
            r = self.download(confirm_network=True)
        self.assertEqual(self.events, ["manifest.json", "manifest.p7s", "verify",
                                      self.p["app_id"]+"-update.zip"])
        self.assertFalse(r["installation_authorized"])
        self.assertFalse(r["production_eligible"])
        self.assertEqual(r, json.loads((self.out/"download-receipt.json").read_text()))

    def test_invalid_trust_never_downloads_archive(self):
        with patch.object(feed, "api", return_value=self.release()), patch.object(feed, "stream", side_effect=self.stream), patch.object(s, "verify_cms", side_effect=w.ValidationError("untrusted")):
            with self.assertRaises(w.ValidationError):
                self.download(confirm_network=True)
        self.assertEqual(self.events, ["manifest.json", "manifest.p7s"])
        self.assertFalse((self.out/"download-receipt.json").exists())

    def test_wrong_signed_archive_metadata(self):
        r = self.release()
        r["assets"][1 if r["assets"][0]["name"] == "manifest.json" else 0]["digest"] = "sha256:"+"0"*64
        with patch.object(feed, "api", return_value=r), patch.object(feed, "stream", side_effect=self.stream), patch.object(s, "verify_cms", side_effect=self.verifier):
            with self.assertRaises(w.ValidationError):
                self.download(confirm_network=True)
        self.assertEqual(self.events, ["manifest.json", "manifest.p7s", "verify"])

    def test_missing_signature_and_opt_in(self):
        r = self.release()
        r["assets"] = [a for a in r["assets"] if a["name"] != "manifest.p7s"]
        with patch.object(feed, "api", return_value=r) as api, patch.object(feed, "stream") as stream:
            with self.assertRaises(w.ValidationError):
                self.download()
            api.assert_not_called()
            with self.assertRaises(w.ValidationError):
                self.download(confirm_network=True)
            stream.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_version_floor_and_identity(self):
        with patch.object(feed, "api") as api:
            with self.assertRaises(w.ValidationError):
                self.download(current_version=self.p["version"], confirm_network=True)
            self.policy["minimum_version"] = "1.0.0"
            with self.assertRaises(w.ValidationError):
                self.download(confirm_network=True)
            self.policy["minimum_version"] = "0.1.0"
            self.policy["app_id"] = "wrong"
            with self.assertRaises(w.ValidationError):
                self.download(confirm_network=True)
            api.assert_not_called()

    def test_wrong_verified_digest(self):
        with patch.object(feed, "api", return_value=self.release()), patch.object(feed, "stream", side_effect=self.stream), patch.object(s, "verify_cms", return_value="0"*64):
            with self.assertRaises(w.ValidationError):
                self.download(confirm_network=True)
        self.assertEqual(self.events, ["manifest.json", "manifest.p7s"])


if __name__ == "__main__":
    unittest.main()
