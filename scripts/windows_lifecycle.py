"""Isolated offline synthetic update lifecycle. Not a production updater.
No network, no executable launch, no writes outside an explicitly created
fixture root. Payload authenticity is NOT established. No recursive deletion.
"""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile
import zipfile
import windows_dist as w

MARKER = ".af-windows-fixture"
STATE = "state.json"

def plain(path):
    s = path.lstat()
    w.need(not stat.S_ISLNK(s.st_mode) and not (getattr(s,"st_file_attributes",0) & 0x400), "Link or reparse point.")
    return s

def safe_root(root):
    root=Path(root).absolute()
    for item in [*reversed(root.parents),root]:
        if item.exists() or item.is_symlink():
            plain(item)
    w.need(root.is_dir() and (root/MARKER).is_file(), "Not a fixture root.")
    plain(root/MARKER)
    w.need((root/MARKER).read_text(encoding="ascii")=="AF-WINDOWS-TEST-ONLY\n", "Not a fixture root.")
    for name in ("versions","data"):
        w.need((root/name).is_dir(), "Missing fixture directory.")
        plain(root/name)
    return root

def initialize(root, profile):
    w.validate_profile(profile)
    w.need(profile["update_adapter"]=="offline-fixture", "Fixture only.")
    root=Path(root).absolute()
    for item in reversed(root.parents):
        if item.exists():
            plain(item)
    root.mkdir()  # refuse existing directory
    (root/MARKER).write_text("AF-WINDOWS-TEST-ONLY\n",encoding="ascii")
    (root/"versions").mkdir()
    (root/"data").mkdir()
    write_state(root,{"app_id":profile["app_id"],"data_schema":profile["data_schema"],"active":None,"previous":None})
    return root

def write_state(root, state):
    target=root/STATE
    if target.exists() or target.is_symlink(): plain(target)
    fd,name=tempfile.mkstemp(prefix=".state-",dir=root)
    with os.fdopen(fd,"w",encoding="utf-8") as out:
        json.dump(state,out,sort_keys=True)
        out.flush()
        os.fsync(out.fileno())
    os.replace(name,target)

def read_state(root, profile):
    plain(root/STATE)
    state=w.read_json(root/STATE)
    w.need(type(state) is dict and set(state)=={"app_id","data_schema","active","previous"}, "Invalid state.")
    w.need(state["app_id"]==profile["app_id"] and state["data_schema"]==profile["data_schema"],"App or data schema mismatch.")
    for key in ("active","previous"):
        if state[key] is not None:
            w.version(state[key])
            folder=root/"versions"/state[key]
            w.need(folder.is_dir(),"Missing managed version.")
            plain(folder)
            plain(folder/profile["exe"])
    return state

def stage(root, profile, manifest, archive, *, confirm=False, health=None):
    """Stage bytes in a fresh directory; health is a synthetic callback only."""
    w.validate_profile(profile)
    w.need(profile["update_adapter"]=="offline-fixture" and confirm is True,"Explicit fixture confirmation required.")
    root=safe_root(root)
    state=read_state(root,profile)
    w.need(profile["rollback_policy"]=="compatible","Data migration requires a separate adapter.")
    current=state["active"] or "0.0.0"
    w.strict(manifest,w.MANIFEST_KEYS)
    for key in ("app_id","architecture","channel","version"):
        w.need(manifest[key]==profile[key],"Manifest/profile mismatch.")
    w.need(w.version(profile["version"])>w.version(current),"Not newer.")
    w.need(w.safe_component(manifest["filename"])==Path(archive).name and manifest["filename"].endswith(".zip"),"Archive filename mismatch.")
    w.need(type(manifest["size"]) is int and 0<manifest["size"]<=w.MAX_ZIP,"Invalid size.")
    w.need(isinstance(manifest["sha256"],str) and w.re.fullmatch("[0-9a-f]{64}",manifest["sha256"]),"Invalid digest.")
    dest=root/"versions"/profile["version"]
    # Fresh directory only; a failed stage stays isolated for manual inspection.
    with Path(archive).open("rb") as stream:
        size,digest=w.sha256_stream(stream)
        w.need(size==manifest["size"] and digest==manifest["sha256"],"Integrity mismatch.")
        stream.seek(0)
        with zipfile.ZipFile(stream) as z:
            w.inspect_zip(z,profile["exe"])
            dest.mkdir()
            for info in z.infolist():
                target=dest.joinpath(*info.filename.rstrip("/").split("/"))
                if info.is_dir():
                    target.mkdir(parents=True,exist_ok=True)
                else:
                    target.parent.mkdir(parents=True,exist_ok=True)
                    with z.open(info) as src, target.open("xb") as out:
                        total=0
                        for chunk in iter(lambda:src.read(1024*1024),b""):
                            total+=len(chunk)
                            w.need(total<=info.file_size,"Expanded size mismatch.")
                            out.write(chunk)
                        w.need(total==info.file_size,"Expanded size mismatch.")
    w.need(health is not None and health(dest) is True,"Synthetic health check failed; active version unchanged.")
    # Recheck state to detect a competing change; not a production interprocess lock.
    w.need(read_state(root,profile)==state,"State changed during staging.")
    write_state(root,dict(state,active=profile["version"],previous=state["active"]))
    return read_state(root,profile)

def rollback(root, profile, *, confirm=False):
    w.validate_profile(profile)
    w.need(profile["update_adapter"]=="offline-fixture" and confirm is True,"Explicit fixture rollback required.")
    root=safe_root(root)
    state=read_state(root,profile)
    w.need(profile["rollback_policy"]=="compatible" and state["previous"] is not None,"Rollback unavailable.")
    write_state(root,dict(state,active=state["previous"],previous=state["active"]))
    return read_state(root,profile)
