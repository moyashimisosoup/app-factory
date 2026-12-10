"""Cross-check initial local build inputs and output receipts; no publication."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import render_windows_fixed_setup as fixed
import render_windows_registration as registration
import windows_local_payload_checks as payload
import windows_dist as w
import windows_update_core as core

def file_hash(path):
    path=core.path_root(path)
    core.plain(path)
    with path.open("rb") as stream:
        return w.sha256_stream(stream)

def preflight(config, pin, guid, plan, source):
    fixed.validate(config)
    registration.wrapper_profile(config,guid)
    w.need(config["pe_signer_sha256"]==pin and config["feed_policy"]["manifest_signer_sha256"]==pin,
           "Local evaluation requires both fixed pins to match selected certificate.")
    p=config["profile"]
    w.need(p["update_adapter"]=="offline-fixture","New evaluation app only; existing migration is separate.")
    # The same strict profile is used for both pipelines.
    return p

def collect(config, root):
    fixed.validate(config)
    p=config["profile"]
    app=p["app_id"]
    root=core.path_root(root)
    core.plain(root,True)
    a=w.read_json(root/"payload"/"payload-receipt.json")
    b=w.read_json(root/"setup"/"build-receipt.json")
    for rec in (a,b):
        w.need(rec["schema_version"]==1 and rec["mode"]=="local-evaluation"
               and rec["app_id"]==app and rec["version"]==p["version"]
               and rec["production_eligible"] is False and rec["publication_authorized"] is False,
               "Evaluation receipt mismatch.")
    w.need(a["manifest_signer_sha256"]==config["feed_policy"]["manifest_signer_sha256"]
           and b["signer_sha256"]==config["pe_signer_sha256"] and a["cryptographic_signature_verified"] is True,
           "Signer receipt mismatch.")
    config_size,config_hash=file_hash(root/"fixed-policy.json")
    w.need(config_hash==b["config_sha256"],"Setup policy changed.")
    expected={app+"-update.zip","manifest.json","manifest.p7s"}
    w.need(len(a["files"])==3 and {f["name"] for f in a["files"]}==expected,"Missing payload assets.")
    paths=[]
    for entry in a["files"]:
        rel="payload/package/"+entry["name"]
        w.need(file_hash(root/rel)==(entry["size"],entry["sha256"]),"Payload changed.")
        paths.append(dict(path=rel,size=entry["size"],sha256=entry["sha256"],
                          release_tag="v"+p["version"]+"-preview"))
    roles={"controller":("controller-signed","AF-Online.exe"),
           "wrapper":("wrapper-signed",app+"-controller-Setup.exe"),
           "bootstrap":("bootstrap-signed",app+"-Setup.exe")}
    w.need(len(b["artifacts"])==3 and {f["role"] for f in b["artifacts"]}==set(roles),"Missing Setup roles.")
    for entry in b["artifacts"]:
        folder,name=roles[entry["role"]]
        rel="setup/"+folder+"/"+name
        w.need(entry["name"]==name and file_hash(root/rel)==(entry["size"],entry["sha256"]),"Setup bytes changed.")
        paths.append(dict(path=rel,size=entry["size"],sha256=entry["sha256"],
                          release_tag=None if entry["role"]=="controller" else "setup-v"+p["version"]+"-preview"))
    bp=w.read_json(root/"setup"/"bootstrap-policy.json")
    wrapper=next(f for f in paths if f["path"].endswith("/"+app+"-controller-Setup.exe"))
    w.need(bp["sha256"]==wrapper["sha256"] and bp["size"]==wrapper["size"]
           and bp["asset"]==app+"-controller-Setup.exe" and bp["tag"]==wrapper["release_tag"]
           and bp["signer_sha256"]==config["pe_signer_sha256"]
           and bp["owner"]==config["feed_policy"]["owner"] and bp["repo"]==config["feed_policy"]["repo"],
           "Bootstrap anchor mismatch.")
    manifest=w.read_json(root/"payload"/"package"/"manifest.json")
    w.inspect_package(p,manifest,root/"payload"/"package"/(app+"-update.zip"),"0.0.0")
    return dict(schema_version=1,app_id=app,version=p["version"],mode="local-evaluation",
                production_eligible=False,publication_authorized=False,
                fixed_policy_sha256=config_hash,artifacts=paths)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    s=p.add_subparsers(dest="mode",required=True)
    a=s.add_parser("prepare")
    for name in ("config","pin","guid","plan","source","profile-out"): a.add_argument(name)
    a=s.add_parser("collect")
    for name in ("config","root"): a.add_argument(name)
    a=p.parse_args()
    c=w.read_json(a.config)
    if a.mode=="prepare":
        profile=preflight(c,a.pin,a.guid,a.plan,a.source)
        # Check original independent EXE plan before either signer is called.
        with Path(a.profile_out).open("x",encoding="utf-8") as stream:
            json.dump(profile,stream,ensure_ascii=True,sort_keys=True)
        payload.review(a.profile_out,a.plan,a.source)
    else:
        result=collect(c,a.root)
        with (Path(a.root)/"distribution-receipt.json").open("x",encoding="utf-8") as stream:
            json.dump(result,stream,indent=2,sort_keys=True)
            stream.write("\n")
if __name__=="__main__":
    main()
