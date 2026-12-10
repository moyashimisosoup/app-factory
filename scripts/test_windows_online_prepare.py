import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import build_windows_package as package
import windows_dist as w
import windows_online_prepare as online
import windows_public_feed as feed
import windows_signed_feed as signed
import windows_update_core as core

EXAMPLE = Path(__file__).resolve().parents[1] / "templates/windows-distribution/app-dist.example.json"


class OnlinePreparationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.profile = w.read_json(EXAMPLE)
        self.policy = {"schema_version": 1, "owner": "example-owner", "repo": "example-app",
                       "app_id": self.profile["app_id"], "architecture": "x64", "channel": "preview",
                       "manifest_signer_sha256": "a"*64, "minimum_version": "0.1.0"}
        self.managed = self.root / "new-parent" / "managed"
        self.output = self.root / "download"

    def release(self, version, **kw):
        return dict({"tag_name": f"v{version}-preview", "draft": False, "prerelease": True}, **kw)

    def bundle(self, ver):
        p = dict(self.profile, version=ver)
        src = self.root / ("src-"+ver)
        src.mkdir()
        (src/p["exe"]).write_bytes(("fictional-"+ver).encode())
        out = self.root / ("pkg-"+ver)
        package.build(p, src, [p["exe"]], out)
        raw = {f.name: f.read_bytes() for f in out.iterdir()}
        raw["manifest.p7s"] = b"synthetic signature; verification is mocked"
        release = self.release(ver, assets=[{"name": name, "size": len(data), "state": "uploaded",
                                           "digest": "sha256:"+hashlib.sha256(data).hexdigest()}
                                          for name, data in raw.items()])
        return p, out, raw, release

    def test_numeric_order_and_paginated_search(self):
        first = [self.release(f"0.1.{i}") for i in range(30)]
        second = [self.release("0.2.0"), self.release("0.10.0"),
                  self.release("2.0.0", draft=True), self.release("3.0.0", prerelease=False)]
        with patch.object(feed, "api", side_effect=[first, second]) as api:
            target = online.select_latest(self.profile, self.policy, "0.1.0", confirm_network=True)
        self.assertEqual(target["version"], "0.10.0")
        self.assertEqual(api.call_count, 2)
        self.assertEqual(self.profile["version"], "0.2.0")

    def test_bounded_listing_and_duplicate_version(self):
        first = [self.release(f"0.1.{i}") for i in range(30)]
        with patch.object(feed, "api", side_effect=[first, [first[0]]]):
            with self.assertRaises(w.ValidationError):
                online.select_latest(self.profile, self.policy, "0.0.0", confirm_network=True)
        pages = [[self.release(f"0.{i+1}.{n}") for n in range(30)] for i in range(5)]
        with patch.object(feed, "api", side_effect=pages):
            with self.assertRaises(w.ValidationError):
                online.select_latest(self.profile, self.policy, "0.0.0", confirm_network=True)

    def test_fresh_root_and_no_newer_do_not_mutate(self):
        self.assertEqual(online.managed_high_water(self.managed, self.profile), "0.0.0")
        with patch.object(feed, "api", return_value=[]) as api:
            with self.assertRaises(w.ValidationError):
                online.prepare(self.profile, self.policy, self.managed, self.output)
            api.assert_not_called()
            result = online.prepare(self.profile, self.policy, self.managed, self.output, confirm_network=True)
        self.assertEqual(result["status"], "no-eligible-newer-release")
        self.assertFalse(self.managed.parent.exists())
        self.assertFalse(self.output.exists())

    def test_rollback_uses_high_water_and_pending_blocks(self):
        self.managed.parent.mkdir()
        core.initialize(self.managed, self.profile)
        for ver in ("0.2.0", "0.10.0"):
            p, out, raw, _ = self.bundle(ver)
            core.apply(self.managed, p, out/"manifest.json", out/(p["app_id"]+"-update.zip"),
                       trusted_manifest_sha256=hashlib.sha256(raw["manifest.json"]).hexdigest(),
                       confirm=True, health=lambda _: True)
        core.rollback(self.managed, self.profile, confirm=True)
        self.assertEqual(online.managed_high_water(self.managed, self.profile), "0.10.0")
        with patch.object(feed, "api", return_value=[self.release("0.3.0")]):
            self.assertEqual(online.prepare(self.profile, self.policy, self.managed, self.output,
                                           confirm_network=True)["status"], "no-eligible-newer-release")
        state = core.state_read(self.managed, self.profile)
        core.atomic_json(self.managed/core.STATE, dict(state, pending={"version": "0.11.0", "stage": "a"*32}))
        with patch.object(feed, "api") as api:
            with self.assertRaises(w.ValidationError):
                online.prepare(self.profile, self.policy, self.managed, self.output, confirm_network=True)
            api.assert_not_called()

    def test_full_preparation_and_recheck_tamper(self):
        p, _, raw, release = self.bundle("0.10.0")
        phases = []
        calls = []
        def stream(url, hosts, max_bytes, **kw):
            name = url.rsplit("/", 1)[-1]
            calls.append(name)
            kw["destination"].write_bytes(raw[name])
        def verify(manifest, signature, pin):
            calls.append("verify")
            self.assertEqual(pin, self.policy["manifest_signer_sha256"])
            return hashlib.sha256(manifest.read_bytes()).hexdigest()
        with patch.object(feed, "api", side_effect=[[self.release("0.2.0"), release], release]), \
             patch.object(feed, "stream", side_effect=stream), patch.object(signed, "verify_cms", side_effect=verify):
            result = online.prepare(self.profile, self.policy, self.managed, self.output, confirm_network=True,
                                    progress=lambda phase, **kw: phases.append(phase))
            self.assertEqual(calls, ["manifest.json", "manifest.p7s", "verify", p["app_id"]+"-update.zip", "verify"])
            self.assertEqual(result["version"], "0.10.0")
            self.assertFalse(result["installation_authorized"])
            self.assertFalse(result["production_eligible"])
            self.assertFalse(self.managed.exists())
            self.assertEqual(phases[-1], "verified-handoff-candidate")
            (self.output / (p["app_id"]+"-update.zip")).write_bytes(b"changed")
            with self.assertRaises(w.ValidationError):
                online.recheck(p, self.policy, self.managed, self.output)

    def test_newest_bad_does_not_fallback(self):
        newer = self.release("0.10.0", assets=[])
        older = self.release("0.2.0")
        with patch.object(feed, "api", side_effect=[[older, newer], newer]) as api, \
             patch.object(feed, "stream") as stream:
            with self.assertRaises(w.ValidationError):
                online.prepare(self.profile, self.policy, self.managed, self.output, confirm_network=True)
            self.assertEqual(api.call_args_list[-1].args[1], "/tags/v0.10.0-preview")
            stream.assert_not_called()
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
