"""Independent receipt-only recovery evaluation. Not connected to Setup/CLI.

The caller must obtain an original receipt pin from independent trusted
installation evidence, NOT from a damaged receipt, directory names or the
newest same-version package. The separate source must have been verified by
the existing signed package gates. No new trust root is defined here.
Only an otherwise intact active payload may be recovered. No deletion,
payload repair, version promotion, registry mutation or license grant.
"""
import json
import os
import re
import tempfile
from pathlib import Path
import windows_dist as w
import windows_update_core as core
from windows_maintenance import inventory


def restore_receipt(root, p, source, *, accepted_receipt_sha256, confirm=False):
    w.need(confirm is True and p["update_adapter"] == "offline-fixture",
           "Explicit offline receipt restoration required.")
    w.need(isinstance(accepted_receipt_sha256, str) and
           re.fullmatch("[0-9a-f]{64}", accepted_receipt_sha256),
           "Independent accepted receipt pin required.")
    root = core.validated_root(root, p)
    source = core.path_root(source)
    w.need(source != root and root not in source.parents and source not in root.parents,
           "Independent verified source required.")
    with core.locked(root):
        state = core.state_read(root, p)
        w.need(state["pending"] is None and state["active"] == p["version"],
               "Exact active version with intact management state required.")
        if state["previous"]:
            core.verify_version(root, p, state["previous"])
        target = root / "versions" / state["active"]
        original = source / "receipt.json"
        core.plain(original)
        with original.open("rb") as stream:
            raw = stream.read(core.MAX_RECEIPT + 1)
        w.need(len(raw) <= core.MAX_RECEIPT and
               core.digest_file(original) == accepted_receipt_sha256,
               "Original receipt pin mismatch.")
        import hashlib
        w.need(hashlib.sha256(raw).hexdigest() == accepted_receipt_sha256,
               "Original receipt bytes mismatch.")
        receipt = json.loads(raw.decode("utf-8"), object_pairs_hook=w.pairs)
        w.need(type(receipt) is dict and receipt.get("version") == state["active"],
               "Original receipt version mismatch.")
        # Reject unknown paths (including empty directories) and non-plain files
        # before writing. Both trees must match the independently pinned receipt.
        source_dirs, source_files = inventory(source)
        target_dirs, target_files = inventory(target)
        w.need(source_dirs == target_dirs and
               source_files - {"receipt.json"} == target_files - {"receipt.json"},
               "Payload inventory differs; no receipt restoration.")
        core.check_tree(source, receipt, p)
        core.check_tree(target, receipt, p)
        dst = target / "receipt.json"
        if dst.exists() or dst.is_symlink():
            core.plain(dst)
            if core.digest_file(dst) == accepted_receipt_sha256:
                core.verify_version(root, p, state["active"])
                return {"status": "already_intact"}
            # A competing parseable receipt is ambiguous, not safe to overwrite.
            with dst.open("rb") as stream:
                old = stream.read(core.MAX_RECEIPT + 1)
            w.need(len(old) <= core.MAX_RECEIPT, "Existing receipt too large.")
            try:
                json.loads(old.decode("utf-8"), object_pairs_hook=w.pairs)
            except (ValueError, UnicodeError):
                pass
            else:
                raise w.ValidationError("Existing receipt is parseable; manual review required.")
        w.need(core.state_read(root, p) == state, "State changed.")
        fd, name = tempfile.mkstemp(prefix=".af-receipt-", dir=target)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, dst)
        finally:
            if os.path.exists(name):
                os.unlink(name)
        core.verify_version(root, p, state["active"])
        w.need(core.state_read(root, p) == state, "State changed.")
        return {"status": "receipt_restored"}
