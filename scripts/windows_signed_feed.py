"""Signed-manifest public feed candidate. Download/inspect only, never execute.
Requires a separately provisioned signer certificate fingerprint and the existing
Windows CMS trust gate. Existing unsigned-preview profiles remain evaluation-only.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import windows_dist as w
import windows_update_core as core
import windows_public_feed as feed

MAX_SIGNATURE = 262144
PIN = re.compile(r"[0-9a-f]{64}")
POLICY_KEYS = {"schema_version", "owner", "repo", "app_id", "architecture",
               "channel", "manifest_signer_sha256", "minimum_version"}


def validate_policy(profile, policy):
    w.validate_profile(profile)
    w.strict(policy, POLICY_KEYS)
    f = {k: policy[k] for k in ("schema_version", "owner", "repo", "channel")}
    feed.validate_feed(f)
    for k in ("app_id", "architecture", "channel"):
        w.need(policy[k] == profile[k], "Feed policy/profile identity mismatch.")
    w.need(isinstance(policy["manifest_signer_sha256"], str)
           and PIN.fullmatch(policy["manifest_signer_sha256"]), "Independent signer pin required.")
    w.need(w.version(policy["minimum_version"]) > (0, 0, 0), "Invalid minimum version.")
    return f


def manifest_digest(manifest):
    with Path(manifest).open("rb") as stream:
        raw = stream.read(feed.MAX_MANIFEST + 1)
    w.need(0 < len(raw) <= feed.MAX_MANIFEST, "Invalid manifest size.")
    return hashlib.sha256(raw).hexdigest()


def verify_cms(manifest, signature, expected_pin):
    """Use the existing production chain/EKU/cryptographic gate without bypass."""
    w.need(os.name == "nt", "Windows CMS verification required.")
    pwsh = shutil.which("pwsh")
    w.need(pwsh is not None, "Trusted local PowerShell 7 is required.")
    gate = Path(__file__).resolve().with_name("verify_windows_manifest.ps1")
    w.need(gate.is_file(), "CMS gate unavailable.")
    result = subprocess.run([pwsh, "-NoProfile", "-NonInteractive", "-File", str(gate),
                             "-Manifest", str(manifest), "-Signature", str(signature),
                             "-ExpectedSignerSha256", expected_pin],
                            capture_output=True, timeout=90, check=False)
    w.need(result.returncode == 0, "Manifest CMS trust verification failed.")
    digest = result.stdout.strip().decode("ascii")
    w.need(PIN.fullmatch(digest) and digest == manifest_digest(manifest),
           "Unexpected CMS verification output or changed manifest.")
    return digest


def download(profile, policy, current_version, output, *, confirm_network=False, progress=None):
    f = validate_policy(profile, policy)
    w.need(confirm_network is True, "Explicit network confirmation required.")
    current = w.version(current_version)
    target = w.version(profile["version"])
    w.need(target >= w.version(policy["minimum_version"]) and target > current,
           "Target is below policy floor or not newer.")
    tag = "v" + profile["version"] + "-preview"
    release = feed.api(f, "/tags/" + tag)
    info = feed.candidate(profile, release)
    w.need(info["version"] == profile["version"], "Unexpected release version.")
    sig = feed.asset(release, "manifest.p7s", MAX_SIGNATURE)
    output = core.path_root(output)
    output.mkdir()
    prefix = ("https://github.com/" + f["owner"] + "/" + f["repo"]
              + "/releases/download/" + tag + "/")

    def get(item):
        path = output / item["name"]
        def notify(done,total):
            if progress:
                progress("downloading-bytes", asset=item["name"], received=done, total=total)
        feed.stream(prefix + item["name"], feed.ASSET_HOSTS, item["size"],
                    destination=path, expected_size=item["size"],
                    expected_sha=item["sha256"], timeout=120, progress=notify if progress else None)
        return path

    # Remote API digests verify transport only. The independent CMS pin and
    # certificate chain authenticate exact manifest bytes BEFORE archive download.
    manifest = get(info["manifest"])
    signature = get(sig)
    if progress: progress("verifying-manifest-signature")
    digest = verify_cms(manifest, signature, policy["manifest_signer_sha256"])
    w.need(isinstance(digest, str) and PIN.fullmatch(digest)
           and digest == info["manifest"]["sha256"] and digest == manifest_digest(manifest),
           "Authenticated manifest bytes changed.")
    m = core.manifest_from_trust(manifest, digest)
    for k in ("app_id", "architecture", "channel", "version"):
        w.need(m[k] == profile[k], "Signed manifest/profile mismatch.")
    archive_meta = info["archive"]
    w.need(m["filename"] == archive_meta["name"] and m["size"] == archive_meta["size"]
           and m["sha256"] == archive_meta["sha256"], "Signed archive metadata mismatch.")
    archive = get(archive_meta)
    if progress: progress("verifying-downloaded-package")
    w.inspect_package(profile, m, archive, current_version)
    w.need(manifest_digest(manifest) == digest, "Manifest changed during download.")
    # This receipt is NOT a reusable trust token or permission to install.
    # An installer must reverify immediately before execution, plus its own PE
    # signer policy and managed state/version checks.
    receipt = {"status": "cms-verified-preview-download", "app_id": profile["app_id"],
               "version": profile["version"], "manifest_sha256": digest,
               "archive_sha256": m["sha256"], "installation_authorized": False,
               "production_eligible": False}
    with (output / "download-receipt.json").open("x", encoding="utf-8") as fp:
        json.dump(receipt, fp, sort_keys=True)
        fp.write("\n")
    return receipt


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("profile", "policy", "output"):
        p.add_argument("--" + key, required=True, type=Path)
    p.add_argument("--current-version", required=True)
    p.add_argument("--confirm-network", action="store_true")
    a = p.parse_args(argv)
    try:
        result = download(w.read_json(a.profile), w.read_json(a.policy),
                          a.current_version, a.output, confirm_network=a.confirm_network)
        print(json.dumps(result, sort_keys=True))
        return 0
    except (ValueError, OSError, TypeError, RuntimeError, subprocess.SubprocessError):
        print("Signed feed download failed; no installation authorized.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
