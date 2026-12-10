"""Strict reviewed local EXE plan and exact ZIP member verification."""
import argparse
import hashlib
import json
import re
import zipfile
import build_windows_package as package
import windows_dist as w

def review(profile, plan, source):
    p=w.validate_profile(w.read_json(profile))
    q=w.read_json(plan)
    w.need(type(q) is dict and set(q)=={"app_id","version","files"}
           and q["app_id"]==p["app_id"] and q["version"]==p["version"]
           and type(q["files"]) is list and 0<len(q["files"])<=100,"Invalid reviewed plan")
    for f in q["files"]:
        w.need(type(f) is dict and set(f)=={"name","sha256"}
               and isinstance(f["name"],str) and "/" not in f["name"]
               and f["name"].lower().endswith(".exe")
               and isinstance(f["sha256"],str) and re.fullmatch("[a-fA-F0-9]{64}",f["sha256"]),
               "Root reviewed EXEs only")
    _,entries=package.validate_inputs(p,source,[x["name"] for x in q["files"]])
    expected={x["name"]:x["sha256"].lower() for x in q["files"]}
    for name,path,_ in entries:
        with path.open("rb") as stream:
            _,digest=w.sha256_stream(stream)
        w.need(digest==expected[name],"Reviewed source hash mismatch")

def check_zip(archive, receipt):
    r=w.read_json(receipt)
    w.need(r["mode"]=="local-evaluation" and r["publication_authorized"] is False
           and r["production_eligible"] is False,"Unexpected signing receipt")
    expected={x["name"]:x["output_sha256"] for x in r["files"]}
    with zipfile.ZipFile(archive) as z:
        w.need(len(z.namelist())==len(expected) and set(z.namelist())==set(expected),"ZIP member mismatch")
        for name,digest in expected.items():
            with z.open(name) as stream:
                _,actual=w.sha256_stream(stream)
            w.need(actual==digest,"Signed member hash mismatch")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    s=p.add_subparsers(dest="mode",required=True)
    r=s.add_parser("review")
    for name in ("profile","plan","source"): r.add_argument(name)
    z=s.add_parser("zip")
    z.add_argument("archive")
    z.add_argument("receipt")
    a=p.parse_args()
    if a.mode=="review": review(a.profile,a.plan,a.source)
    else: check_zip(a.archive,a.receipt)
if __name__=="__main__":
    main()
