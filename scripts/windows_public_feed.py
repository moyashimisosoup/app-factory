"""Opt-in public GitHub Releases preview feed. No authentication or auto-apply.
The download requires independently authorized manifest SHA256. Private apps
use owner-authenticated out-of-band transfer instead; never embed a PAT.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import time
from urllib.parse import urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener
from urllib.error import URLError, HTTPError
import windows_dist as w
import windows_update_core as core

API_HOSTS={"api.github.com"}
ASSET_HOSTS={"github.com","release-assets.githubusercontent.com","objects.githubusercontent.com"}
MAX_API=4*1024*1024
MAX_MANIFEST=65536
FEED_KEYS={"schema_version","owner","repo","channel"}

def validate_feed(feed):
    w.strict(feed,FEED_KEYS)
    w.need(isinstance(feed["owner"],str) and re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?",feed["owner"]),"Invalid GitHub owner.")
    w.need(isinstance(feed["repo"],str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}",feed["repo"]) and not feed["repo"].endswith("."),"Invalid GitHub repository.")
    w.need(feed["channel"]=="preview","Only public preview feed supported.")
    return feed

def guard(url,hosts):
    u=urlsplit(url)
    w.need(u.scheme=="https" and u.hostname in hosts and u.port in (None,443) and u.username is None and u.password is None and not u.fragment,"Unapproved download host.")
    return url

class RestrictedRedirect(HTTPRedirectHandler):
    max_redirections=5
    max_repeats=2
    def __init__(self,hosts): self.hosts=hosts
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        w.need(self.hosts!=API_HOSTS,"API redirects are refused; review repository identity.")
        guard(newurl,self.hosts)
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def stream(url,hosts,max_bytes,*,destination=None,expected_size=None,expected_sha=None,timeout=60,progress=None):
    guard(url,hosts)
    deadline=time.monotonic()+timeout
    req=Request(url,headers={"User-Agent":"AppFactory-Windows-Preview","Accept":"application/vnd.github+json" if hosts==API_HOSTS else "application/octet-stream","Accept-Encoding":"identity"})
    h=hashlib.sha256();total=0;buf=bytearray()
    out=None
    try:
        if progress: progress(0,expected_size)
        if destination is not None: out=Path(destination).open("xb")
        with build_opener(RestrictedRedirect(hosts)).open(req,timeout=10) as res:
            guard(res.geturl(),hosts)
            while True:
                w.need(time.monotonic()<=deadline,"Download deadline exceeded.")
                chunk=res.read(65536)
                if not chunk: break
                total+=len(chunk)
                w.need(total<=max_bytes,"Download exceeds limit.")
                h.update(chunk)
                if out is not None: out.write(chunk)
                else: buf.extend(chunk)
                if progress: progress(total,expected_size)
        if expected_size is not None: w.need(total==expected_size,"Download size mismatch.")
        if expected_sha is not None: w.need(h.hexdigest()==expected_sha,"Download SHA256 mismatch.")
        return bytes(buf) if out is None else {"size":total,"sha256":h.hexdigest()}
    except (HTTPError,URLError,TimeoutError):
        raise w.ValidationError("Public feed request failed.") from None
    finally:
        if out is not None: out.close()
    # Partial files are retained in the new isolated directory, never applied.

def api(feed,suffix):
    validate_feed(feed)
    raw=stream("https://api.github.com/repos/"+feed["owner"]+"/"+feed["repo"]+"/releases"+suffix,API_HOSTS,MAX_API,timeout=20)
    return json.loads(raw.decode("utf-8"),object_pairs_hook=w.pairs)

def release_version(release):
    if type(release) is not dict or release.get("draft") is not False or release.get("prerelease") is not True:
        return None
    tag=release.get("tag_name")
    if not isinstance(tag,str) or not tag.startswith("v") or not tag.endswith("-preview"): return None
    try: w.version(tag[1:-8])
    except w.ValidationError: return None
    return tag[1:-8]

def asset(release,name,limit):
    entries=release.get("assets")
    w.need(type(entries) is list and len(entries)<=200,"Invalid release assets.")
    matches=[a for a in entries if type(a) is dict and a.get("name")==name]
    w.need(len(matches)==1,"Required release asset missing or ambiguous.")
    a=matches[0]
    w.need(a.get("state")=="uploaded" and type(a.get("size")) is int and 0<a["size"]<=limit,"Invalid release asset size/state.")
    digest=a.get("digest")
    w.need(isinstance(digest,str) and re.fullmatch(r"sha256:[0-9a-f]{64}",digest),"GitHub asset digest required.")
    return {"name":name,"size":a["size"],"sha256":digest[7:]}

def candidate(profile,release):
    ver=release_version(release)
    w.need(ver is not None,"Not an eligible public preview release.")
    return {"version":ver,
            "manifest":asset(release,"manifest.json",MAX_MANIFEST),
            "archive":asset(release,profile["app_id"]+"-update.zip",w.MAX_ZIP),
            "authenticity_verified":False,"installation_authorized":False}

def check(profile,feed,current_version,*,confirm_network=False):
    w.validate_profile(profile);validate_feed(feed)
    w.need(confirm_network is True,"Explicit network confirmation required.")
    current=w.version(current_version)
    releases=api(feed,"?per_page=30")
    w.need(type(releases) is list and len(releases)<=30,"Invalid release list.")
    eligible=[r for r in releases if release_version(r) is not None and w.version(release_version(r))>current]
    if not eligible: return {"status":"no-newer-in-checked-window","checked_limit":30}
    newest=max(eligible,key=lambda r:w.version(release_version(r)))
    return {"status":"candidate","checked_limit":30,**candidate(profile,newest)}

def download(profile,feed,version,trusted_manifest_sha256,output,*,confirm_network=False):
    w.validate_profile(profile);validate_feed(feed)
    w.need(confirm_network is True,"Explicit network confirmation required.")
    w.need(version==profile["version"] and w.version(version)>(0,0,0),"Use explicitly reviewed target profile/version.")
    w.need(isinstance(trusted_manifest_sha256,str) and re.fullmatch("[0-9a-f]{64}",trusted_manifest_sha256),"Independent manifest SHA256 required.")
    tag="v"+version+"-preview"
    release=api(feed,"/tags/"+tag)
    info=candidate(profile,release)
    w.need(info["version"]==version and info["manifest"]["sha256"]==trusted_manifest_sha256,"Release does not match independently trusted manifest digest.")
    output=core.path_root(output);output.mkdir()
    prefix="https://github.com/"+feed["owner"]+"/"+feed["repo"]+"/releases/download/"+tag+"/"
    for item in (info["manifest"],info["archive"]):
        stream(prefix+item["name"],ASSET_HOSTS,item["size"],destination=output/item["name"],expected_size=item["size"],expected_sha=item["sha256"],timeout=120)
        if item is info["manifest"]:
            m=core.manifest_from_trust(output/item["name"],trusted_manifest_sha256)
            for key in ("app_id","architecture","channel","version"): w.need(m[key]==profile[key],"Manifest/profile mismatch.")
            w.need(m["filename"]==info["archive"]["name"] and m["size"]==info["archive"]["size"] and m["sha256"]==info["archive"]["sha256"],"Release archive metadata mismatch.")
    w.inspect_package(profile,m,output/info["archive"]["name"],"0.0.0")
    return {"status":"downloaded-and-checked","installation_authorized":False,"version":version}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile",type=Path,required=True)
    parser.add_argument("--feed",type=Path,required=True)
    subs=parser.add_subparsers(dest="command",required=True)
    q=subs.add_parser("check");q.add_argument("--current-version",required=True);q.add_argument("--confirm-network",action="store_true")
    q=subs.add_parser("download");q.add_argument("--version",required=True);q.add_argument("--trusted-manifest-sha256",required=True);q.add_argument("--output",type=Path,required=True);q.add_argument("--confirm-network",action="store_true")
    args=parser.parse_args(argv)
    try:
        p=w.read_json(args.profile);f=w.read_json(args.feed)
        result=check(p,f,args.current_version,confirm_network=args.confirm_network) if args.command=="check" else download(p,f,args.version,args.trusted_manifest_sha256,args.output,confirm_network=args.confirm_network)
        print(json.dumps(result,ensure_ascii=True))
        return 0
    except (ValueError,OSError,RuntimeError,TypeError):
        print("Public feed check/download failed; no update applied.",file=sys.stderr)
        return 2
if __name__=="__main__":
    raise SystemExit(main())
