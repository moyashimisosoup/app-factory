"""Read-only final signed candidate gate, independent of the signing provider.

Uses the existing pinned-leaf Authenticode and CMS gates. No signing, launch,
installation, publication, trust changes, or production approval. Only the
current root-EXE evaluation packaging contract is supported.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import zipfile
import sys

import windows_dist as w
import windows_update_core as core
import windows_signed_feed as signed
import windows_online_install as install
import windows_verifier_runtime as runtime
import render_windows_fixed_setup as fixed
import derive_windows_bootstrap_policy as bridge

def names(config):
    fixed.validate(config)
    app=config["profile"]["app_id"]
    return {app+"-Setup.exe",app+"-controller-Setup.exe","AF-Online.exe",
            app+"-update.zip","manifest.json","manifest.p7s"}

def digest(path):
    core.plain(path)
    with path.open("rb") as stream:
        size,h=w.sha256_stream(stream)
    return {"size":size,"sha256":h}

def snapshot(folder, expected):
    folder=core.path_root(folder)
    core.plain(folder,True)
    w.need({p.name for p in folder.iterdir()}==set(expected),"Unexpected/missing final asset.")
    return {name:digest(folder/name) for name in sorted(expected)}

def verify(config, bootstrap_policy, folder, reviewed):
    """Review final immutable bytes supplied via independently approved inputs.

    reviewed is the independent six-file size/hash map, not a receipt generated
    or downloaded automatically by this gate. It must be approved separately.
    """
    expected=names(config)
    folder=core.path_root(folder)
    w.need(type(reviewed) is dict and set(reviewed)==expected,"Independent final asset review required.")
    for entry in reviewed.values():
        w.need(type(entry) is dict and set(entry)=={"size","sha256"}
               and type(entry["size"]) is int and 0<entry["size"]<=w.MAX_ZIP,
               "Invalid reviewed asset size.")
        install.validate_pin(entry["sha256"])
    before=snapshot(folder,expected)
    w.need(before==reviewed,"Final asset differs from reviewed bytes.")
    p=config["profile"]
    app=p["app_id"]
    policy=config["feed_policy"]
    pin=config["pe_signer_sha256"]
    wrapper=folder/(app+"-controller-Setup.exe")
    w.need(bridge.derive(config,wrapper,pin)==bootstrap_policy,"Bootstrap policy mismatch.")
    manifest=folder/"manifest.json"
    signature=folder/"manifest.p7s"
    archive=folder/(app+"-update.zip")
    md=signed.verify_cms(manifest,signature,policy["manifest_signer_sha256"])
    w.need(md==before["manifest.json"]["sha256"],"Signed manifest changed.")
    m=core.manifest_from_trust(manifest,md)
    w.need(w.version(p["version"])>=w.version(policy["minimum_version"]),"Version below policy floor.")
    w.inspect_package(p,m,archive,"0.0.0")
    # No execution, no managed-state writes. Use reviewed bounded exact ZIP
    # bytes, extract only root EXEs into a new temporary inspection directory.
    with tempfile.TemporaryDirectory(prefix="af-final-review-") as tmp:
        tmp=Path(tmp)
        allow=tmp/"outer.json"
        outer=sorted(n for n in expected if n.endswith(".exe"))
        allow.write_text(json.dumps(outer),encoding="utf-8")
        result=runtime.run_gate("verify_windows_signatures.ps1",
                                ["-Root",folder,"-Allowlist",allow,
                                 "-ExpectedSignerSha256",pin],timeout=180)
        w.need(result.returncode==0,"Final Setup/controller signature rejected.")
        extracted=tmp/"payload"
        extracted.mkdir()
        with archive.open("rb") as stream:
            size,h=w.sha256_stream(stream)
            w.need((size,h)==(m["size"],m["sha256"]),"Archive changed.")
            stream.seek(0)
            with zipfile.ZipFile(stream) as z:
                w.inspect_zip(z,p["exe"])
                for info in z.infolist():
                    name=info.filename
                    w.need(not info.is_dir() and "/" not in name and name.lower().endswith(".exe"),
                           "Only reviewed root EXE payloads supported by this candidate gate.")
                    total=0
                    with z.open(info) as src,(extracted/name).open("xb") as out:
                        for chunk in iter(lambda:src.read(1024*1024),b""):
                            total+=len(chunk)
                            w.need(total<=info.file_size,"Expanded size mismatch.")
                            out.write(chunk)
                    w.need(total==info.file_size,"Expanded size mismatch.")
        w.need(install.verify_pe_tree(extracted,p["exe"],pin) is True,"Payload signature rejected.")
    w.need(snapshot(folder,expected)==before,"Final assets changed during verification.")
    # Cannot prove wrapper contents, embedded policy, build provenance or actual
    # provider eligibility by examining adjacent files. No approval token.
    return {"app_id":app,"version":p["version"],"status":"signed-candidate-gates-passed",
            "assets":before,"manifest_signer_sha256":policy["manifest_signer_sha256"],
            "pe_signer_sha256":pin,"embedded_policy_verified":False,
            "wrapper_content_verified":False,"provenance_verified":False,
            "production_eligible":False,"publication_authorized":False}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("config","bootstrap-policy","folder","reviewed-assets"):
        p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args(argv)
    try:
        result=verify(w.read_json(a.config),w.read_json(a.bootstrap_policy),
                      a.folder,w.read_json(a.reviewed_assets))
        print(json.dumps(result,sort_keys=True))
        return 0
    except (ValueError,OSError,KeyError,TypeError,RuntimeError,subprocess.SubprocessError,zipfile.BadZipFile):
        print("Final signed candidate review failed; no publication authorized.",file=sys.stderr)
        return 2

if __name__=="__main__":
    raise SystemExit(main())
