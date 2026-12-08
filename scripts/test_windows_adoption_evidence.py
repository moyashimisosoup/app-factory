import json
import tempfile
import unittest
from pathlib import Path
import windows_adoption_evidence as w

class AdoptionTests(unittest.TestCase):
    def record(self, target="unsigned-preview"):
        return w.new_record("fictional-app", "a"*40, "b"*40,
                            "1.0.0" if target == "signed-production" else "1.0.0-preview", target)

    def filled(self, target="unsigned-preview"):
        record = self.record(target)
        for key in record["artifacts"]:
            record["artifacts"][key] = "c"*64
        for key in record["gates"]:
            record["gates"][key] = {"status": "passed", "evidence": ["record:"+key]}
        return record

    def test_new_record_is_incomplete(self):
        result = w.summarize(self.record())
        self.assertFalse(result["record_complete"])
        self.assertIn("physical_non_admin_acceptance", result["pending_gates"])
        self.assertEqual(len(result["missing_artifact_digests"]), 3)

    def test_complete_not_authorization(self):
        for target in ("unsigned-preview", "signed-production"):
            result = w.summarize(self.filled(target))
            self.assertTrue(result["record_complete"])
            self.assertFalse(result["release_authorized"])
            self.assertFalse(result["evidence_independently_verified"])

    def test_failed_or_missing_artifact(self):
        record = self.filled()
        record["gates"]["windows_ci"]["status"] = "failed"
        record["artifacts"]["installer"] = None
        result = w.summarize(record)
        self.assertFalse(result["record_complete"])
        self.assertEqual(result["failed_gates"], ["windows_ci"])

    def test_production_cannot_omit_signing(self):
        record = self.filled("signed-production")
        del record["gates"]["authenticated_manifest"]
        with self.assertRaises(ValueError):
            w.validate(record)

    def test_pass_requires_evidence(self):
        record = self.record()
        record["gates"]["windows_ci"]["status"] = "passed"
        with self.assertRaises(ValueError):
            w.validate(record)

    def test_no_private_urls_or_path_traversal(self):
        for ref in ("https://example.invalid/private", "record:../../secret", "record:foo/"):
            record = self.record()
            record["gates"]["windows_ci"] = {"status":"passed", "evidence":[ref]}
            with self.assertRaises(ValueError):
                w.validate(record)

    def test_no_moving_commit_or_zero_digest(self):
        record = self.record()
        record["kit_commit"] = "main"
        with self.assertRaises(ValueError):
            w.validate(record)
        record = self.record()
        record["artifacts"]["installer"] = "0"*64
        with self.assertRaises(ValueError):
            w.validate(record)

    def test_duplicate_json_keys_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"record.json"
            path.write_text('{"schema_version":1,"schema_version":2}', encoding="utf-8")
            with self.assertRaises(ValueError):
                w.read(path)

    def test_strict_schema_and_stable_production_version(self):
        record = self.record()
        record["extra"] = True
        with self.assertRaises(ValueError):
            w.validate(record)
        with self.assertRaises(ValueError):
            w.new_record("fictional-app", "a"*40, "b"*40, "1.0.0-preview", "signed-production")

    def test_candidate_binding_rejects_stale_record(self):
        record = self.filled()
        expected = {key: record[key] for key in
                    ("app_id", "kit_commit", "app_commit", "version", "target")}
        w.assert_candidate(record, **expected)
        for key, changed in (("app_id","other-app"),("kit_commit","d"*40),
                             ("app_commit","e"*40),("version","1.0.1-preview"),
                             ("target","signed-production")):
            with self.assertRaises(ValueError):
                w.assert_candidate(record, **dict(expected, **{key: changed}))

    def test_record_input_size_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"oversized.json"
            path.write_bytes(b" "*65537)
            with self.assertRaises(ValueError):
                w.read(path)

if __name__ == "__main__":
    unittest.main()
