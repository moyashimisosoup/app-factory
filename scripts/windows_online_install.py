"""Gated online installation evaluation adapter, not a production channel.
Trusted local configuration and a controlled, dedicated managed root are required.
No trust enrollment, unsigned fallback, implicit migration, or publication.
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import windows_dist as w
import windows_online_prepare as online
import windows_signed_feed as signed
import windows_update_core as core
import windows_update_worker as worker

PE_TYPES = {".exe", ".dll", ".msi"}
# The existing Windows gate does not support these types. Do not silently
# skip them, even if they are not recognizable PE images.
UNSUPPORTED_EXECUTABLES = {".pyd", ".sys", ".ocx", ".scr", ".cpl", ".com",
                          ".bat", ".cmd", ".ps1", ".vbs", ".js", ".wsf", ".hta",
                          ".psm1", ".psd1", ".msix", ".appx"}
HEX = re.compile(r"[0-9a-f]{64}")


def validate_pin(pin):
    w.need(isinstance(pin, str) and HEX.fullmatch(pin), "Independent PE signer pin required.")


def pe_inventory(folder, entry):
    folder = core.path_root(folder)
    core.plain(folder, True)
    result = []
    for current, dirs, names in os.walk(folder, followlinks=False):
        current = Path(current)
        core.plain(current, True)
        for directory in dirs:
            core.plain(current / directory, True)
        for name in names:
            path = current / name
            core.plain(path)
            suffix = path.suffix.lower()
            w.need(suffix not in UNSUPPORTED_EXECUTABLES, "Unsupported executable type.")
            with path.open("rb") as stream:
                mz = stream.read(2) == b"MZ"
            w.need(not mz or suffix in PE_TYPES, "PE with unsupported or disguised suffix.")
            if suffix in PE_TYPES:
                relative = path.relative_to(folder).as_posix()
                # The existing verifier validates individual components again.
                result.append(relative)
    w.need(entry in result and 0 < len(result) <= w.MAX_FILES, "Missing executable inventory.")
    return sorted(result)


def verify_pe_tree(folder, entry, pin):
    """Run original, independently pinned Authenticode gate; no bypass."""
    validate_pin(pin)
    w.need(os.name == "nt", "Windows Authenticode verification required.")
    inventory = pe_inventory(folder, entry)
    pwsh = shutil.which("pwsh")
    gate = Path(__file__).resolve().with_name("verify_windows_signatures.ps1")
    w.need(pwsh is not None and gate.is_file(), "Trusted local PowerShell 7 and PE gate required.")
    # A new isolated file outside staged payload: do not mutate its receipt.
    with tempfile.TemporaryDirectory(prefix="af-pe-list-") as tmp:
        allowlist = Path(tmp) / "allowlist.json"
        allowlist.write_text(json.dumps(inventory), encoding="utf-8")
        result = subprocess.run(
            [pwsh, "-NoProfile", "-NonInteractive", "-File", str(gate),
             "-Root", str(folder), "-Allowlist", str(allowlist),
             "-ExpectedSignerSha256", pin],
            capture_output=True, timeout=180, check=False)
        w.need(result.returncode == 0, "Authenticode publisher/timestamp verification failed.")
    return True


def separate_paths(root, folder):
    root, folder = Path(root).absolute(), Path(folder).absolute()
    w.need(".." not in root.parts and ".." not in folder.parts, "Ambiguous root path.")
    w.need(not root.is_relative_to(folder) and not folder.is_relative_to(root),
           "Download and managed roots must be separate.")
    return root, folder


def apply_prepared(profile, policy, pe_pin, root, folder, *,
                   confirm_install=False, progress=None):
    """Reverify, then invoke the existing transactional core with gated health.

    Existing offline state is not silently migrated. A pre-existing active
    payload is checked against the same PE pin; signed preview is still a
    separate evaluation route, never a claim of production-grade state trust.
    """
    w.need(confirm_install is True, "Explicit installation/update approval required.")
    signed.validate_policy(profile, policy)
    validate_pin(pe_pin)
    root, folder = separate_paths(root, folder)
    def report(stage, **details):
        if progress:
            progress(stage, **details)
    report("rechecking-before-install", version=profile["version"])
    receipt = online.recheck(profile, policy, root, folder)
    digest = receipt["manifest_sha256"]
    manifest = folder / "manifest.json"
    archive = folder / (profile["app_id"] + "-update.zip")
    if not root.exists():
        # Only a dedicated local parent supplied by the reviewed adapter.
        if not root.parent.exists():
            core.path_root(root.parent).mkdir()
        core.initialize(root, profile)
    else:
        # Never treat previously installed unsigned binaries as an approved
        # migration. Gate both retained versions before preparing the new one.
        existing = core.validated_root(root, profile)
        with core.locked(existing):
            state = core.state_read(existing, profile)
            w.need(state["pending"] is None, "Recover interrupted update first.")
            w.need((state["high_water"] or "0.0.0") == receipt["previous_high_water"],
                   "Managed state changed; retry.")
            for name in ("active", "previous"):
                if state[name]:
                    exe = core.verify_version(existing, profile, state[name])
                    w.need(verify_pe_tree(exe.parent, profile["exe"], pe_pin) is True,
                           "Existing PE policy mismatch; migration not authorized.")
    def health(exe):
        # core.apply holds the shared lock, rechecks the trusted manifest and
        # ZIP bytes, extracts to isolation and verifies the staged file receipt.
        # Do not launch any staged executable before Authenticode succeeds.
        report("verifying-staged-publisher", version=profile["version"])
        if verify_pe_tree(exe.parent, profile["exe"], pe_pin) is not True:
            return False
        report("testing-isolated-launch", version=profile["version"])
        return worker.smoke(exe) is True
    report("installing-staged-version", version=profile["version"])
    state = core.apply(root, profile, manifest, archive,
                       trusted_manifest_sha256=digest, confirm=True, health=health)
    w.need(state["active"] == profile["version"], "Unexpected active version.")
    report("installed-preview", version=profile["version"])
    return {"status": "installed-preview", "active": state["active"],
            "previous": state["previous"], "high_water": state["high_water"],
            "production_eligible": False, "publication_authorized": False}


def run_online(profile, policy, pe_pin, root, folder, *, confirm_network=False,
               confirm_install=False, progress=None):
    w.need(confirm_install is True, "Explicit installation/update approval required.")
    validate_pin(pe_pin)
    root, folder = separate_paths(root, folder)
    prepared = online.prepare(profile, policy, root, folder,
                              confirm_network=confirm_network, progress=progress)
    if prepared["status"] == "no-eligible-newer-release":
        return prepared
    w.need(prepared["status"] == "verified-handoff-candidate", "Unexpected preparation result.")
    target = dict(profile, version=prepared["version"])
    return apply_prepared(target, policy, pe_pin, root, folder,
                          confirm_install=True, progress=progress)


def launch(profile, pe_pin, root, *, confirm_launch=False):
    """Separate opt-in launch, retaining the core's process lifetime lock."""
    w.need(confirm_launch is True, "Explicit launch approval required.")
    validate_pin(pe_pin)
    with core.launch_entry(root, profile) as exe:
        w.need(verify_pe_tree(exe.parent, profile["exe"], pe_pin) is True,
               "Installed PE verification failed.")
        worker.reset_dll_directory()
        return subprocess.run([str(exe)], cwd=exe.parent, check=False).returncode


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("profile", "managed-root"):
        p.add_argument("--" + name, required=True, type=Path)
    p.add_argument("--pe-signer-sha256", required=True)
    sub = p.add_subparsers(dest="command", required=True)
    for name in ("install-latest", "apply-prepared"):
        q = sub.add_parser(name)
        q.add_argument("--policy", required=True, type=Path)
        q.add_argument("--download-dir", required=True, type=Path)
        q.add_argument("--confirm-install", action="store_true")
        if name == "install-latest":
            q.add_argument("--confirm-network", action="store_true")
    q = sub.add_parser("launch")
    q.add_argument("--confirm-launch", action="store_true")
    a = p.parse_args(argv)
    def progress(stage, **kw):
        print(json.dumps({"stage": stage, **kw}, sort_keys=True), file=sys.stderr, flush=True)
    try:
        profile = w.read_json(a.profile)
        if a.command == "launch":
            return launch(profile, a.pe_signer_sha256, a.managed_root,
                          confirm_launch=a.confirm_launch)
        policy = w.read_json(a.policy)
        if a.command == "install-latest":
            result = run_online(profile, policy, a.pe_signer_sha256, a.managed_root,
                                a.download_dir, confirm_network=a.confirm_network,
                                confirm_install=a.confirm_install, progress=progress)
        else:
            result = apply_prepared(profile, policy, a.pe_signer_sha256, a.managed_root,
                                    a.download_dir, confirm_install=a.confirm_install,
                                    progress=progress)
        print(json.dumps(result, sort_keys=True))
        return 0
    except (ValueError, OSError, RuntimeError, TypeError, subprocess.SubprocessError, KeyboardInterrupt):
        print("Online installation stopped; inspect managed status before retrying.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
