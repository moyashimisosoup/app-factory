"""Bounded offline same-version maintenance using the existing update engine.
Repair requires the original receipt. Explicit receipt restoration requires an
exact match between the installed payload and the independently trusted bundle.
"""
import json
import os
from pathlib import Path
import tempfile
import windows_dist as w
import windows_update_core as core


def inventory(folder):
    core.plain(folder, True)
    dirs, files = set(), set()
    def fail(error):
        raise error
    for current, subdirs, names in os.walk(folder, followlinks=False, onerror=fail):
        current = Path(current)
        core.plain(current, True)
        for name in subdirs:
            path = current / name
            core.plain(path, True)
            dirs.add(path.relative_to(folder).as_posix())
        for name in names:
            path = current / name
            core.plain(path)
            files.add(path.relative_to(folder).as_posix())
    return dirs, files


def restore_verified_receipt(target, source):
    """Replace only missing or unreadable metadata after matching every owned path."""
    receipt, expected = target / "receipt.json", source / "receipt.json"
    desired_dirs, desired_files = inventory(source)
    actual_dirs, actual_files = inventory(target)
    payload = desired_files - {"receipt.json"}
    w.need(actual_dirs == desired_dirs and actual_files - {"receipt.json"} == payload,
           "Installed payload inventory differs from the trusted package.")
    w.need(all(core.digest_file(target / name) == core.digest_file(source / name) for name in payload),
           "Installed payload bytes differ from the trusted package.")
    if "receipt.json" in actual_files:
        w.need(core.plain(receipt).st_size <= core.MAX_RECEIPT, "Receipt too large.")
        if core.digest_file(receipt) == core.digest_file(expected):
            return False
        try:
            with receipt.open("rb") as stream:
                raw = stream.read(core.MAX_RECEIPT + 1)
            w.need(len(raw) <= core.MAX_RECEIPT, "Receipt too large.")
            json.loads(raw.decode("utf-8"), object_pairs_hook=w.pairs)
        except (json.JSONDecodeError, UnicodeError):
            pass
        else:
            raise w.ValidationError("Readable receipt disagrees with the trusted package.")
    os.replace(expected, receipt)
    return True


def repair(root, p, manifest, archive, *, trusted_manifest_sha256, confirm=False, health=None,
           restore_receipt=False):
    w.need(confirm is True and callable(health), "Explicit repair approval and isolated health adapter required.")
    w.need(p["update_adapter"] == "offline-fixture" and p["rollback_policy"] == "compatible",
           "Offline compatible evaluation only.")
    root = core.validated_root(root, p)
    with core.locked(root):
        state = core.state_read(root, p)
        w.need(state["pending"] is None, "Recover interrupted update first.")
        w.need(state["active"] == p["version"], "Repair must target the exact active version.")
        target = root / "versions" / p["version"]
        core.plain(target, True)
        receipt = target / "receipt.json"
        if not restore_receipt:
            w.need(core.plain(receipt).st_size <= core.MAX_RECEIPT, "Receipt too large.")
        # Reuse the complete existing manifest, archive, extraction, receipt
        # and isolated smoke validation in a separate managed root.
        with tempfile.TemporaryDirectory(prefix="repair-", dir=root / "staging") as work:
            staged_root = core.initialize(Path(work) / "managed", p)
            core.apply(staged_root, p, manifest, archive,
                       trusted_manifest_sha256=trusted_manifest_sha256,
                       confirm=True, health=health)
            source = staged_root / "versions" / p["version"]
            expected = source / "receipt.json"
            if restore_receipt:
                w.need(core.state_read(root, p) == state, "State changed before receipt restoration.")
                restored = restore_verified_receipt(target, source)
                core.verify_version(root, p, state["active"])
                return {"status": "receipt_verified", "version": p["version"], "restored": restored}
            w.need(core.digest_file(receipt) == core.digest_file(expected),
                   "Original receipt differs from independently verified package.")
            desired_dirs, desired_files = inventory(source)
            actual_dirs, actual_files = inventory(target)
            w.need(actual_dirs <= desired_dirs and actual_files <= desired_files,
                   "Unknown installed paths; no repair performed.")
            w.need(core.state_read(root, p) == state, "State changed during repair.")
            # Only restore owned paths from the exact accepted package.
            # Atomic per-file replacement; retry after interruption is safe.
            # State, previous version and high-water are never rewritten.
            for name in sorted(desired_dirs - actual_dirs, key=lambda n: (n.count("/"), n)):
                (target / name).mkdir()
            repaired = 0
            for name in sorted(desired_files - {"receipt.json"}):
                src, dst = source / name, target / name
                if name in actual_files and core.digest_file(dst) == core.digest_file(src):
                    continue
                os.replace(src, dst)
                repaired += 1
            core.verify_version(root, p, state["active"])
            w.need(core.state_read(root, p) == state, "State changed during repair.")
            return {"status": "repaired", "version": p["version"], "restored_files": repaired}
