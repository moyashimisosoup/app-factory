"""Bridge reviewed fixed policy and exact final wrapper bytes to bootstrap policy."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import render_windows_fixed_setup as fixed
import render_windows_bootstrap as bootstrap
import windows_update_core as core
import windows_dist as w

def derive(config, wrapper, signer_pin):
    fixed.validate(config)
    profile, policy = config["profile"], config["feed_policy"]
    wrapper = core.path_root(wrapper)
    core.plain(wrapper)
    with wrapper.open("rb") as f:
        size, digest = w.sha256_stream(f)
    c = dict(schema_version=1, app_id=profile["app_id"], display_name=profile["display_name"],
             owner=policy["owner"], repo=policy["repo"], tag="setup-v"+profile["version"]+"-preview",
             asset=wrapper.name, size=size, sha256=digest, signer_sha256=signer_pin)
    return bootstrap.validate(c)

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("config","wrapper","output"):
        p.add_argument("--"+name,type=Path,required=(name=="config"))
    p.add_argument("--signer-sha256")
    p.add_argument("--check-wrapper-guid")
    a=p.parse_args(argv)
    if a.check_wrapper_guid:
        import render_windows_registration as registration
        registration.wrapper_profile(w.read_json(a.config),a.check_wrapper_guid)
        return 0
    if not all((a.wrapper,a.output,a.signer_sha256)):
        p.error('wrapper, output and signer SHA-256 required')
    result=derive(w.read_json(a.config),a.wrapper,a.signer_sha256)
    with a.output.open("x",encoding="utf-8") as f:
        json.dump(result,f,ensure_ascii=True,sort_keys=True)
        f.write("\n")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
