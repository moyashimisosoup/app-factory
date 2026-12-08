"""Read-only compatibility audit of existing unsigned app distribution packages.

Never extracts, executes, signs, repackages or authorizes installation. A
pinned release digest is byte-integrity evidence, not publisher authentication.
No application-specific source is copied; the public asset contracts are
independently implemented here. Intended for clean CI outputs or public ZIPs.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import stat
import sys
import unicodedata
import zipfile
import windows_dist as w
import windows_public_feed as feed

CONTRACTS={
    "komu-desk":{
        "owner":"yama-books","repo":"komu-desk",
        "asset":"komu-desk-windows-x64-preview.zip",
        "required":("KOMU-DESK.exe","KOMU-DESK.dll","KOMU-DESK.runtimeconfig.json"),
        "max_zip":250_000_000,"max_expanded":600_000_000,"max_entries":4000,
        "extra":("KOMU-DESK-Setup.exe","SETUP-SHA256.txt"),
    },
    "pdf-works":{
        "owner":"moyashimisosoup","repo":"pdf-works",
        "asset":"pdf-works-windows-x64-preview.zip",
        "required":("PDFWorks.exe",),
        "max_zip":250_000_000,"max_expanded":800_000_000,"max_entries":8000,
        "extra":("corresponding-source.json","SOURCE-AND-LICENSES.txt"),
    },
}
RESERVED=w.RESERVED | {"COM\u00b9","COM\u00b2","COM\u00b3","LPT\u00b9","LPT\u00b2","LPT\u00b3"}
PRIVATE_EXT={".pdf",".docx",".xlsx",".xls",".csv",".db",".sqlite",".sqlite3",".pem",".pfx",".p12",".key",".log"}
PRIVATE_NAMES={"data.json","data.json.previous","credentials.json","secrets.json","token.json",".env"}
PRIVATE_DIRS={"privatedata","user-data","userdata","credentials","secrets","backups"}

def component(s):
    w.need(isinstance(s,str) and 0<len(s)<=255 and s not in (".","..") and not s.endswith((" ",".")), "Unsafe Windows component.")
    w.need(not any(ch in '<>:"\\|?*' or ord(ch)<32 or ord(ch)==127 for ch in s), "Unsafe Windows component.")
    w.need(s.split(".")[0].rstrip(" ").upper() not in RESERVED,"Reserved Windows component.")

def folded(s):
    return unicodedata.normalize("NFC",s).casefold()

def checksum(raw,name):
    w.need(type(raw) is bytes and 0<len(raw)<=4096,"Invalid checksum length.")
    match=re.fullmatch(r"([0-9a-fA-F]{64})[ \t]+\*?"+re.escape(name),raw.decode("ascii").strip())
    w.need(match is not None,"Checksum does not match expected fixed asset.")
    return match[1].lower()

def inspect_zip(app,z):
    c=CONTRACTS[app]
    entries=z.infolist()
    w.need(0<len(entries)<=c["max_entries"],"Invalid entry count.")
    seen={};spellings={};files=set();total=0
    for e in entries:
        raw=e.orig_filename
        w.need(raw==e.filename and "\\" not in raw,"Unsafe ZIP path.")
        directory=e.is_dir()
        name=raw[:-1] if directory else raw
        parts=name.split("/")
        w.need(0<len(parts)<=40 and len(name)<=480,"ZIP path limit exceeded.")
        for part in parts:component(part)
        for i in range(1,len(parts)+1):
            prefix="/".join(parts[:i])
            w.need(spellings.setdefault(folded(prefix),prefix)==prefix,"Case or Unicode spelling collision.")
        key=folded(name)
        w.need(key not in seen,"Duplicate ZIP entry.")
        seen[key]=directory
        mode=stat.S_IFMT(e.external_attr>>16)
        w.need(mode in (0,stat.S_IFREG,stat.S_IFDIR) and not (e.external_attr&0x400),"Link/reparse/special ZIP entry.")
        w.need(mode==0 or (mode==stat.S_IFDIR)==directory,"ZIP type mismatch.")
        w.need(not(e.flag_bits&1) and e.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED),"Unsupported ZIP encoding.")
        w.need(not directory or e.file_size==0,"Directory contains bytes.")
        total+=e.file_size
        w.need(total<=c["max_expanded"],"Expanded size limit exceeded.")
        low=parts[-1].casefold()
        suffix=Path(low).suffix
        w.need(not any(p.casefold() in PRIVATE_DIRS for p in parts[:-1]) and low not in PRIVATE_NAMES and suffix not in PRIVATE_EXT,"Potential private material.")
        if app=="komu-desk":
            w.need(suffix not in {".bin",".ps1",".bat",".cmd"} and not re.fullmatch(r"(roster|attendance|calendar-state)\.bin(\.previous)?",low),"Unexpected private data or script.")
        else:
            w.need(not directory and (name=="PDFWorks.exe" or (len(parts)>1 and parts[0]=="_internal")),"Unexpected PDF Works layout.")
        if not directory:files.add(name)
    filekeys={folded(n) for n in files}
    for key in seen:
        parts=key.split("/")
        for i in range(1,len(parts)):w.need("/".join(parts[:i]) not in filekeys,"File/directory collision.")
    for required in c["required"]:
        w.need(required in files and z.getinfo(required).file_size>0,"Required entry missing.")
    if app=="pdf-works":w.need(any(n.startswith("_internal/") for n in files),"PyInstaller runtime missing.")
    w.need(z.testzip() is None,"ZIP CRC mismatch.")
    return {"files":len(files),"expanded_bytes":total}

def inspect(app,archive,sums,expected_sha,expected_size):
    c=CONTRACTS[app]
    w.need(type(expected_size) is int and 0<expected_size<=c["max_zip"],"Invalid expected size.")
    w.need(isinstance(expected_sha,str) and re.fullmatch("[0-9a-f]{64}",expected_sha),"Expected SHA256 required.")
    w.need(checksum(sums,c["asset"])==expected_sha,"Checksum and pinned digest differ.")
    archive=Path(archive)
    w.need(archive.name==c["asset"],"Fixed asset name mismatch.")
    with archive.open("rb") as stream:
        size,digest=w.sha256_stream(stream)
        w.need(size==expected_size and digest==expected_sha,"Archive size/hash mismatch.")
        stream.seek(0)
        with zipfile.ZipFile(stream) as z:report=inspect_zip(app,z)
    return {"app":app,"sha256":digest,"bytes":size,**report,"authenticity_verified":False,"installation_authorized":False}

def audit_public(app,record,output):
    c=CONTRACTS[app]
    w.need(set(record)=={"tag","assets"} and isinstance(record["tag"],str) and re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+-preview",record["tag"]),"Invalid pinned tag.")
    assets=record["assets"]
    required={c["asset"],"SHA256SUMS.txt",*c["extra"]}
    w.need(type(assets) is dict and set(assets)==required,"Pinned asset list mismatch.")
    release=feed.api({"schema_version":1,"owner":c["owner"],"repo":c["repo"],"channel":"preview"},"/tags/"+record["tag"])
    w.need(feed.release_version(release) is not None and release["tag_name"]==record["tag"],"Not a published preview.")
    for name in required:
        limit=c["max_zip"] if name==c["asset"] else (100_000_000 if name.endswith(".exe") else 65536)
        info=feed.asset(release,name,limit)
        w.need(assets[name]=={"size":info["size"],"sha256":info["sha256"]},"Release metadata differs from pinned observation.")
    output=Path(output);output.mkdir()
    prefix=f"https://github.com/{c['owner']}/{c['repo']}/releases/download/{record['tag']}/"
    for name in sorted(required):
        entry=assets[name]
        feed.stream(prefix+name,feed.ASSET_HOSTS,entry["size"],destination=output/name,expected_size=entry["size"],expected_sha=entry["sha256"],timeout=180)
    report=inspect(app,output/c["asset"],(output/"SHA256SUMS.txt").read_bytes(),assets[c["asset"]]["sha256"],assets[c["asset"]]["size"])
    if app=="komu-desk":
        name="KOMU-DESK-Setup.exe"
        w.need(checksum((output/"SETUP-SHA256.txt").read_bytes(),name)==assets[name]["sha256"],"Installer checksum mismatch.")
        with (output/name).open("rb") as stream:w.need(stream.read(2)==b"MZ","Installer lacks PE magic.")
        report["installer_integrity_verified"]=True
    else:
        obj=w.read_json(output/"corresponding-source.json")
        w.need(type(obj) is dict and bool(obj) and bool((output/"SOURCE-AND-LICENSES.txt").read_text(encoding="utf-8-sig").strip()),"Source notice missing.")
        report["source_notice_present"]=True
    return {**report,"tag":record["tag"],"public_asset_metadata_matched":True,"executed":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    public=sub.add_parser("public")
    public.add_argument("--pins",type=Path,required=True)
    public.add_argument("--output",type=Path,required=True)
    public.add_argument("--confirm-public-download",action="store_true")
    local=sub.add_parser("local")
    local.add_argument("--app",choices=sorted(CONTRACTS),required=True)
    local.add_argument("--archive",type=Path,required=True)
    local.add_argument("--checksum",type=Path,required=True)
    local.add_argument("--expected-sha256",required=True)
    local.add_argument("--expected-size",type=int,required=True)
    args=p.parse_args()
    try:
        if args.command=="local":
            with args.checksum.open("rb") as stream:sums=stream.read(4097)
            print(json.dumps(inspect(args.app,args.archive,sums,args.expected_sha256,args.expected_size),ensure_ascii=True))
            return 0
        w.need(args.confirm_public_download,"Explicit public download confirmation required.")
        pins=w.read_json(args.pins)
        w.need(set(pins)==set(CONTRACTS),"Invalid pin set.")
        args.output.mkdir()
        for app,record in pins.items():
            print(json.dumps(audit_public(app,record,args.output/app),ensure_ascii=True),flush=True)
        return 0
    except w.ValidationError as exc:
        # ValidationError messages are fixed local policy strings, not payloads/URLs.
        print("Package audit failed: "+str(exc),file=sys.stderr)
        return 2
    except (ValueError,OSError,RuntimeError,TypeError,zipfile.BadZipFile,KeyError) as exc:
        print("Package audit failed ("+type(exc).__name__+"). No execution or installation.",file=sys.stderr)
        return 2

if __name__=="__main__":raise SystemExit(main())
