"""Render native, fixed-policy online bootstrap source. No network or signing."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import re
import windows_dist as w
import windows_public_feed as feed

KEYS={"schema_version","app_id","display_name","owner","repo","tag","asset",
      "size","sha256","signer_sha256"}
MAX_BYTES=64*1024*1024
HEX=re.compile("[0-9a-f]{64}")
TEMPLATE=Path(__file__).resolve().parents[1]/"templates/windows-distribution/small-bootstrap.cs.tpl"

def validate(c):
    w.strict(c,KEYS)
    w.need(isinstance(c["app_id"],str) and w.SLUG.fullmatch(c["app_id"]),"Invalid app identity.")
    w.need(isinstance(c["display_name"],str) and 1<=len(c["display_name"])<=80
           and all(ch.isprintable() for ch in c["display_name"]),"Invalid app name.")
    feed.validate_feed(dict(schema_version=1,owner=c["owner"],repo=c["repo"],channel="preview"))
    w.need(isinstance(c["tag"],str) and c["tag"].startswith("setup-v")
           and c["tag"].endswith("-preview"),"Fixed preview Setup tag required.")
    w.version(c["tag"][7:-8])
    w.need(c["asset"]==c["app_id"]+"-controller-Setup.exe","Unexpected wrapper asset name.")
    w.need(type(c["size"]) is int and 0<c["size"]<=MAX_BYTES,"Invalid wrapper size.")
    for k in ("sha256","signer_sha256"):
        w.need(isinstance(c[k],str) and HEX.fullmatch(c[k]),"Independent reviewed SHA-256 required.")
    return c

def render(c,output):
    validate(c)
    url="https://github.com/"+c["owner"]+"/"+c["repo"]+"/releases/download/"+c["tag"]+"/"+c["asset"]
    fields={"APP":json.dumps(c["display_name"],ensure_ascii=True),
            "URL":json.dumps(url),"ASSET":json.dumps(c["asset"]),
            "SIZE":str(c["size"]),"HASH":json.dumps(c["sha256"]),
            "PIN":json.dumps(c["signer_sha256"])}
    text=TEMPLATE.read_text(encoding="utf-8")
    # Replace placeholders in a single pass; user metadata cannot add directives.
    text=re.sub(r"@@([A-Z]+)@@",lambda m: fields[m.group(1)],text)
    with Path(output).open("x",encoding="utf-8-sig") as f:
        f.write(text)

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args(argv)
    render(w.read_json(a.config),a.output)
    return 0

if __name__=="__main__":
    raise SystemExit(main())
