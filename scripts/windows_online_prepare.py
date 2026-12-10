"""Online Setup preparation candidate; no execution or automatic installation.

The profile, signer policy and managed-root location are local trusted inputs.
A signed feed is not allowed to promote the existing unsigned-preview worker
to a production channel. Preparation is deliberately read-only for managed state.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import subprocess
import sys

import windows_dist as w
import windows_public_feed as feed
import windows_signed_feed as signed
import windows_update_core as core

PAGE_SIZE = 30
MAX_PAGES = 5


def managed_high_water(root, profile):
    """Inspect the installed high-water mark, not merely the active/rolled-back version."""
    w.validate_profile(profile)
    root = Path(root).absolute()
    # A fresh per-user installation may not have created its dedicated parent.
    # Every existing ancestor must be a plain local directory.
    for path in [*reversed(root.parents), root]:
        if path.exists() or path.is_symlink():
            core.plain(path, True)
    if not root.exists():
        return "0.0.0"
    root = core.validated_root(root, profile)
    with core.locked(root):
        state = core.state_read(root, profile)
        w.need(state["pending"] is None, "Interrupted update requires recovery.")
        for name in ("active", "previous"):
            if state[name] is not None:
                core.verify_version(root, profile, state[name])
        return state["high_water"] or "0.0.0"


def select_latest(profile, policy, current, *, confirm_network=False, progress=None):
    f = signed.validate_policy(profile, policy)
    w.need(confirm_network is True, "Explicit network confirmation required.")
    baseline = w.version(current)
    floor = w.version(policy["minimum_version"])
    versions = {}
    for page in range(1, MAX_PAGES + 1):
        if progress:
            progress("checking-releases", page=page)
        releases = feed.api(f, f"?per_page={PAGE_SIZE}&page={page}")
        w.need(type(releases) is list and len(releases) <= PAGE_SIZE, "Invalid release page.")
        for release in releases:
            ver = feed.release_version(release)
            if ver is None:
                continue
            parsed = w.version(ver)
            w.need(parsed not in versions, "Duplicate release version; retry discovery.")
            versions[parsed] = ver
        if len(releases) < PAGE_SIZE:
            break
    else:
        # Do not call a partially searched window the latest release.
        raise w.ValidationError("Release listing exceeded bounded discovery window.")
    eligible = [v for v in versions if v > baseline and v >= floor]
    if not eligible:
        return None
    # No fall back to an earlier release if the selected newest release is
    # incomplete, unsigned, invalid or fails verification.
    return dict(profile, version=versions[max(eligible)])


def recheck(profile, policy, managed_root, folder):
    """Reauthenticate exact downloaded files immediately before handoff.
    The result is evidence only: no executable is launched, no worker invoked.
    """
    signed.validate_policy(profile, policy)
    current = managed_high_water(managed_root, profile)
    w.need(w.version(profile["version"]) > w.version(current)
           and w.version(profile["version"]) >= w.version(policy["minimum_version"]),
           "Prepared version is stale or below policy floor.")
    folder = core.path_root(folder)
    core.plain(folder, True)
    manifest = folder / "manifest.json"
    signature = folder / "manifest.p7s"
    archive = folder / (profile["app_id"] + "-update.zip")
    for path in (manifest, signature, archive):
        core.plain(path)
    digest = signed.verify_cms(manifest, signature, policy["manifest_signer_sha256"])
    m = core.manifest_from_trust(manifest, digest)
    w.inspect_package(profile, m, archive, current)
    w.need(signed.manifest_digest(manifest) == digest, "Manifest changed during preparation.")
    w.need(managed_high_water(managed_root, profile) == current, "Managed state changed; retry.")
    return {"status": "verified-handoff-candidate", "app_id": profile["app_id"],
            "version": profile["version"], "previous_high_water": current,
            "manifest_sha256": digest, "archive_sha256": m["sha256"],
            "installation_authorized": False, "production_eligible": False}


def prepare(profile, policy, managed_root, output, *, confirm_network=False, progress=None):
    def report(stage, **kw):
        if progress:
            progress(stage, **kw)
    signed.validate_policy(profile, policy)
    w.need(confirm_network is True, "Explicit network confirmation required.")
    report("checking-installed-state")
    current = managed_high_water(managed_root, profile)
    target = select_latest(profile, policy, current,
                           confirm_network=True, progress=progress)
    if target is None:
        report("no-eligible-newer-release")
        return {"status": "no-eligible-newer-release", "previous_high_water": current,
                "installation_authorized": False, "production_eligible": False}
    report("authenticating-and-downloading", version=target["version"])
    signed.download(target, policy, current, output, confirm_network=True, progress=progress)
    report("rechecking-before-handoff", version=target["version"])
    result = recheck(target, policy, managed_root, output)
    w.need(result["previous_high_water"] == current, "Installed version changed; retry.")
    # No executable action or durable authorization token is emitted.
    report("verified-handoff-candidate", version=target["version"])
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("profile", "policy", "managed-root", "output"):
        p.add_argument("--" + name, required=True, type=Path)
    p.add_argument("--confirm-network", action="store_true")
    p.add_argument("--progress", action="store_true")
    a = p.parse_args(argv)
    def progress(stage, **kw):
        print(json.dumps({"stage": stage, **kw}, sort_keys=True), file=sys.stderr, flush=True)
    try:
        result = prepare(w.read_json(a.profile), w.read_json(a.policy), a.managed_root, a.output,
                         confirm_network=a.confirm_network,
                         progress=progress if a.progress else None)
        print(json.dumps(result, sort_keys=True))
        return 0
    except (ValueError, OSError, TypeError, RuntimeError, subprocess.SubprocessError, KeyboardInterrupt):
        print("Online preparation stopped; no installation was authorized.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
