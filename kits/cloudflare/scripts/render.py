"""Cloudflare Kit v0.1 evaluation renderer: new directory only, no network."""
import argparse
import json
import re
from pathlib import Path
import shutil

ROOT=Path(__file__).resolve().parents[1]
MODULES={"Core","Auth","Database","Sync","Storage","Scheduler","Monitor"}
FILES={
    "Core":["package.json",".gitignore","src/index.mjs","tests/core.test.mjs",
            "wrangler.config.ts","cloudflare.config.ts","deploy-candidate.yml.disabled"],
    "Auth":["modules/auth.mjs","tests/auth.test.mjs"],
    "Database":["migrations/0001_initial.sql","tests/database_test.py"],
    "Sync":["modules/sync.mjs","tests/sync.test.mjs"],
    "Storage":["modules/storage.md"],
    "Scheduler":["modules/scheduler.md"],
    "Monitor":["modules/monitor.mjs","tests/monitor.test.mjs"]
}
def need(value,message):
    if not value:
        raise ValueError(message)
def unique(pairs):
    d={}
    for key,value in pairs:
        need(key not in d,"Duplicate JSON key")
        d[key]=value
    return d
def read(path):
    with Path(path).open("rb") as f:
        raw=f.read(65537)
    need(len(raw)<=65536,"Profile too large")
    return json.loads(raw,object_pairs_hook=unique)
def validate(p):
    need(type(p) is dict and set(p)=={"schema_version","app_id","slug","modules","plan","fixture","environments","remote_deploy"},"Unexpected fields")
    need(type(p["schema_version"]) is int and p["schema_version"]==1,"Schema version")
    need(type(p["fixture"]) is bool and p["remote_deploy"] is False and p["plan"]=="free","Evaluation/free only; remote deployment blocked")
    need(isinstance(p["app_id"],str) and re.fullmatch(r"APP-[0-9]{3,8}",p["app_id"]),"Registered APP-ID required")
    need((p["app_id"]=="APP-000")==p["fixture"],"APP-000 reserved for synthetic sample")
    need(isinstance(p["slug"],str) and re.fullmatch(r"[a-z][a-z0-9-]{2,38}[a-z0-9]",p["slug"]),"Invalid slug")
    m=p["modules"]
    need(type(m) is list and all(isinstance(v,str) for v in m) and len(set(m))==len(m) and "Core" in m and set(m)<=MODULES,"Invalid modules")
    need("Sync" not in m or {"Auth","Database"}<=set(m),"Sync requires Auth and Database")
    e=p["environments"]
    need(type(e) is dict and set(e)=={"staging","production"},"Both environments required")
    ids=[]
    for mode,v in e.items():
        need(type(v) is dict and set(v)=={"worker","account_id","d1_id"},"Unexpected environment fields")
        need(v["worker"]==p["slug"]+"-"+mode,"Worker must be mode-specific")
        need(v["account_id"] is None,"Live account IDs prohibited in evaluation renderer")
        if "Database" in m:
            need(isinstance(v["d1_id"],str) and re.fullmatch(r"00000000-0000-4000-8000-00000000000[12]",v["d1_id"]),"Only fictional D1 identifiers")
            ids.append(v["d1_id"])
        else:
            need(v["d1_id"] is None,"Unused D1 binding")
    need(len(set(ids))==len(ids),"D1 environment collision")
    return p
def render(profile,output):
    p=validate(profile)
    output=Path(output)
    need(not output.exists() and not output.is_symlink(),"Output must be new")
    names=sorted({file for m in p["modules"] for file in FILES[m]})
    output.mkdir()
    for name in names:
        src=ROOT/"template"/name
        dst=output/name
        dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,dst)
    with (output/"kit-profile.json").open("x",encoding="utf8") as f:
        json.dump(p,f,indent=2,sort_keys=True)
        f.write("\n")
    return names
def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("profile",type=Path)
    a.add_argument("output",type=Path)
    v=a.parse_args()
    render(read(v.profile),v.output)
if __name__=="__main__":
    main()
