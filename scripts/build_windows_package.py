"""Build unsigned preview ZIP + manifest from an explicit build-file allowlist.
No source discovery, secrets, remote access, execution, signing or publication.
A successful build proves integrity only, not package authenticity or authorization.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import zipfile
import windows_dist as w

def plain(path, directory=False):
    s=path.lstat()
    w.need(not stat.S_ISLNK(s.st_mode) and not (getattr(s,"st_file_attributes",0)&0x400),"Build path is a link/reparse point.")
    w.need(stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode),"Unexpected build path type.")
    return s

def validate_inputs(profile,build_root,allowlist):
    w.validate_profile(profile)
    root=Path(build_root).absolute()
    for p in reversed(root.parents):
        plain(p,True)
    plain(root,True)
    w.need(type(allowlist) is list and 0<len(allowlist)<=w.MAX_FILES,"Invalid file allowlist.")
    entries=[]
    seen=set()
    total=0
    for name in allowlist:
        w.need(isinstance(name,str) and 0<len(name)<=240,"Invalid build filename.")
        parts=name.split("/")
        w.need(len(parts)<=24,"Build path too deep.")
        for part in parts: w.safe_component(part)
        key=name.casefold()
        w.need(key not in seen,"Duplicate/colliding build file.")
        seen.add(key)
        # Keep obvious credential/config/user-data files out of even accidental allowlists.
        forbidden={"userdata","user-data","private-data","data","secrets","credentials","logs","backups"}
        w.need(not any(x.casefold() in forbidden for x in parts[:-1]),"User data directory forbidden.")
        low=parts[-1].casefold()
        w.need(low not in {".env","settings.json","credentials.json","secrets.json","token.json"} and
               not low.endswith((".pem",".pfx",".p12",".key",".sqlite",".sqlite3",".db",".log",".csv",".xlsx",".xls")),
               "Potential private material forbidden.")
        current=root
        for component in parts[:-1]:
            current=current/component
            plain(current,True)
        src=current/parts[-1]
        s=plain(src)
        total+=s.st_size
        w.need(total<=w.MAX_UNPACKED,"Expanded package exceeds limit.")
        entries.append((name,src,s.st_size))
    w.need(profile["exe"] in allowlist,"Root executable must be explicitly listed.")
    return root,entries

def build(profile,build_root,allowlist,output):
    root,entries=validate_inputs(profile,build_root,allowlist)
    output=Path(output).absolute()
    # Never place output inside the build tree or an existing path.
    w.need(not output.is_relative_to(root),"Output must be outside build tree.")
    for p in reversed(output.parents): plain(p,True)
    output.mkdir()
    archive=output/(profile["app_id"]+"-update.zip")
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,path,expected_size in sorted(entries):
            # The build directory is a trusted, quiescent CI output. This is not
            # a sandbox for an adversary concurrently mutating the filesystem.
            plain(path)
            info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED
            info.create_system=3
            info.external_attr=(stat.S_IFREG|0o644)<<16
            count=0
            with path.open("rb") as src,z.open(info,"w") as dst:
                for chunk in iter(lambda:src.read(1024*1024),b""):
                    count+=len(chunk)
                    w.need(count<=expected_size,"Build file changed.")
                    dst.write(chunk)
            w.need(count==expected_size,"Build file changed.")
    with archive.open("rb") as f:
        size,digest=w.sha256_stream(f)
    manifest={"schema_version":1,"app_id":profile["app_id"],"architecture":profile["architecture"],
              "channel":profile["channel"],"version":profile["version"],"filename":archive.name,
              "size":size,"sha256":digest}
    # Verify against the same inspector used by update-contract tests.
    w.need(w.version(profile["version"])>(0,0,0),"Preview must be newer than zero.")
    report=w.inspect_package(profile,manifest,archive,"0.0.0")
    with (output/"manifest.json").open("x",encoding="utf-8") as out:
        json.dump(manifest,out,ensure_ascii=False,indent=2)
        out.write("\n")
    return {"status":"unsigned-preview-built","manifest":manifest,"inspection":report,
            "publication_authorized":False}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for field in ("profile","build_root","allowlist","output"):
        parser.add_argument(field,type=Path)
    args=parser.parse_args()
    try:
        result=build(w.read_json(args.profile),args.build_root,w.read_json(args.allowlist),args.output)
        print(json.dumps(result,ensure_ascii=True,indent=2))
    except (ValueError,OSError,zipfile.BadZipFile,RuntimeError,TypeError):
        print("Package build failed. No publication. Inspect isolated output before retrying.",file=__import__("sys").stderr)
        return 2
    return 0
if __name__=="__main__":
    raise SystemExit(main())
