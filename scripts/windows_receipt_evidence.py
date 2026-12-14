"""Owner-controlled offline receipt evidence evaluation, not Setup integration.

Capture only from a healthy accepted version and an independently verified
original source (caller has applied the existing signature/package gates).
The expected manifest SHA256 must be independently authorized. The external
directory is selected and protected by the owner; it is NOT a new crypto trust
root and must not be recreated from a damaged install. No network or registry.
"""
import json
import os
from pathlib import Path
import re
import tempfile
import windows_dist as w
import windows_update_core as core
from windows_maintenance import inventory

MAX_EVIDENCE = 16384


def external_directory(root, directory):
    directory = core.path_root(directory)
    core.plain(directory, True)
    w.need(directory != root and root not in directory.parents and directory not in root.parents,
           "Separate owner-controlled evidence directory required.")
    return directory


def read_evidence(path, p):
    core.plain(path)
    with path.open("rb") as stream:
        raw = stream.read(MAX_EVIDENCE + 1)
    w.need(len(raw) <= MAX_EVIDENCE, "Evidence size limit.")
    e = json.loads(raw.decode("utf-8"), object_pairs_hook=w.pairs)
    w.strict(e, {"schema_version", "identity", "version", "accepted_high_water",
                 "manifest_sha256", "receipt_sha256"})
    w.need(type(e["schema_version"]) is int and e["schema_version"] == 1 and
           e["identity"] == core.identity(p) and e["version"] == p["version"] and
           w.version(e["accepted_high_water"]) >= w.version(e["version"]),
           "Evidence identity or version mismatch.")
    for key in ("manifest_sha256", "receipt_sha256"):
        w.need(isinstance(e[key], str) and re.fullmatch("[0-9a-f]{64}", e[key]),
               "Invalid evidence digest.")
    return e


def capture(root, p, source, directory, *, trusted_manifest_sha256, confirm=False):
    w.need(confirm is True and p["update_adapter"] == "offline-fixture",
           "Explicit offline evidence capture required.")
    w.need(isinstance(trusted_manifest_sha256, str) and
           re.fullmatch("[0-9a-f]{64}", trusted_manifest_sha256),
           "Independent manifest trust required.")
    root = core.validated_root(root, p)
    directory = external_directory(root, directory)
    source = core.path_root(source)
    core.plain(source, True)
    w.need(source != root and root not in source.parents and source not in root.parents and
           source != directory and source not in directory.parents and directory not in source.parents,
           "Independent verified source required.")
    with core.locked(root):
        s = core.state_read(root, p)
        w.need(s["pending"] is None and s["active"] == p["version"],
               "Exact accepted active version required.")
        target = root / "versions" / s["active"]
        core.verify_version(root, p, s["active"])
        original = source / "receipt.json"
        core.plain(original)
        with original.open("rb") as stream:
            raw = stream.read(core.MAX_RECEIPT + 1)
        w.need(len(raw) <= core.MAX_RECEIPT, "Receipt size limit.")
        receipt = json.loads(raw.decode("utf-8"), object_pairs_hook=w.pairs)
        w.need(type(receipt) is dict and receipt.get("manifest_sha256") == trusted_manifest_sha256 and
               receipt.get("version") == p["version"], "Verified source manifest or version mismatch.")
        core.check_tree(source, receipt, p)
        w.need(inventory(target) == inventory(source), "Inventory mismatch.")
        digest = core.digest_file(original)
        w.need(digest == core.digest_file(target / "receipt.json"), "Accepted receipt differs from source.")
        record = {"schema_version": 1, "identity": core.identity(p), "version": p["version"],
                  "accepted_high_water": s["high_water"], "manifest_sha256": trusted_manifest_sha256,
                  "receipt_sha256": digest}
        path = directory / ("receipt-pin-" + p["version"] + ".json")
        if path.exists() or path.is_symlink():
            prior = read_evidence(path, p)
            # A later rollback can raise high-water but cannot replace evidence.
            w.need(all(prior[k] == record[k] for k in record if k != "accepted_high_water") and
                   w.version(prior["accepted_high_water"]) <= w.version(s["high_water"]),
                   "Conflicting prior evidence; do not overwrite.")
            return prior
        w.need(core.state_read(root, p) == s, "State changed.")
        fd, tmp = tempfile.mkstemp(prefix=".receipt-pin-", dir=directory)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(record, stream, sort_keys=True, separators=(",", ":"))
                stream.flush()
                os.fsync(stream.fileno())
            # Atomic create-if-absent. Unsupported filesystems fail closed;
            # never fall back to overwriting an existing evidence file.
            os.link(tmp, path)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        w.need(read_evidence(path, p) == record, "Evidence readback mismatch.")
        return record


def accepted_pin(root, p, directory, *, trusted_manifest_sha256):
    """Load a previously captured owner-protected pin; no auto-recapture."""
    root = core.validated_root(root, p)
    directory = external_directory(root, directory)
    with core.locked(root):
        s = core.state_read(root, p)
        w.need(s["pending"] is None and s["active"] == p["version"],
               "Exact active version required.")
        e = read_evidence(directory / ("receipt-pin-" + p["version"] + ".json"), p)
        w.need(e["manifest_sha256"] == trusted_manifest_sha256 and
               w.version(e["accepted_high_water"]) <= w.version(s["high_water"]),
               "Evidence manifest or high-water mismatch.")
        return e["receipt_sha256"]
