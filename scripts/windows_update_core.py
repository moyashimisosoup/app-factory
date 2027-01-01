"""Shared offline update engine candidate; trusted local owner/CI only.

Requires an independently trusted SHA256 of the exact manifest. A digest
downloaded beside a ZIP is NOT independent authorization. No remote feed,
certificate enrollment, elevation, recursive deletion, or automatic approval.
The app adapter must use a separate worker after the app exits and implement
an isolated health check that never opens production data. Same-user hostile
processes and power-loss durability beyond atomic file replacement are out of scope.
"""
from __future__ import annotations
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import uuid
import zipfile
import windows_dist as w

MARKER=".af-managed-update-v1"
STATE="active-state.json"
STATE_MIRROR="state-recovery-v1.json"
MIRROR_MARKER=".af-state-recovery-v1"
LOCK="update.lock"
MAX_RECEIPT=4*1024*1024

def plain(path, directory=False):
    s=path.lstat()
    w.need(not stat.S_ISLNK(s.st_mode) and not (getattr(s,"st_file_attributes",0)&0x400),"Link or reparse point.")
    w.need(stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode),"Unexpected path type.")
    return s

def path_root(root):
    root=Path(root).absolute()
    for p in reversed(root.parents):
        plain(p,True)
    return root

def identity(p):
    w.validate_profile(p)
    return {k:p[k] for k in ("app_id","installer_guid","exe","architecture","channel","data_schema","rollback_policy","signing_policy")}

def initialize(root,p,*,mirrored=False):
    root=path_root(root)
    ident=identity(p)
    w.need(p["rollback_policy"]=="compatible","Migration adapter required.")
    w.need(not mirrored or p["update_adapter"]=="offline-fixture","Mirrored state is offline evaluation only.")
    root.mkdir()
    # An old worker must reject a mirrored root rather than silently bypass
    # its two-copy state gate. Legacy roots retain the original marker format.
    marker={"identity":ident,"state_format":"mirrored-v1"} if mirrored else ident
    (root/MARKER).write_text(json.dumps(marker),encoding="utf-8")
    (root/"versions").mkdir()
    (root/"staging").mkdir()
    (root/LOCK).write_bytes(b"\0")
    initial={"identity":ident,"active":None,"previous":None,"pending":None,"high_water":None}
    if mirrored:
        atomic_json(root/MIRROR_MARKER,ident)
        atomic_json(root/STATE_MIRROR,initial)
    atomic_json(root/STATE,initial)
    return root

def validated_root(root,p):
    root=path_root(root)
    plain(root,True);plain(root/MARKER);plain(root/LOCK)
    ident=identity(p)
    marker=w.read_json(root/MARKER)
    w.need(marker in (ident,{"identity":ident,"state_format":"mirrored-v1"}),"Managed root identity mismatch.")
    for name in ("versions","staging"): plain(root/name,True)
    return root

@contextmanager
def locked(root):
    plain(root/LOCK)
    with (root/LOCK).open("r+b") as stream:
        stream.seek(0)
        if os.name=="nt":
            import msvcrt
            try: msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
            except OSError: raise w.ValidationError("Managed app is busy.") from None
        else:
            import fcntl
            try: fcntl.flock(stream.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
            except OSError: raise w.ValidationError("Managed app is busy.") from None
        try: yield
        finally:
            stream.seek(0)
            if os.name=="nt": msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)
            else: fcntl.flock(stream.fileno(),fcntl.LOCK_UN)

def atomic_json(target,obj):
    if target.exists() or target.is_symlink(): plain(target)
    fd,name=tempfile.mkstemp(prefix=".atomic-",dir=target.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as out:
            json.dump(obj,out,sort_keys=True,separators=(",",":"))
            out.flush();os.fsync(out.fileno())
        os.replace(name,target)
    finally:
        if os.path.exists(name): os.unlink(name)

def digest_file(path):
    plain(path)
    h=hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def read_state_file(path,p):
    plain(path)
    s=w.read_json(path)
    w.need(type(s) is dict and set(s)=={"identity","active","previous","pending","high_water"} and s["identity"]==identity(p),"Invalid managed state.")
    for key in ("active","previous","high_water"):
        if s[key] is not None: w.version(s[key])
    if s["active"] is not None:
        w.need(s["high_water"] is not None and w.version(s["active"])<=w.version(s["high_water"]),"Invalid high-water mark.")
    if s["previous"] is not None:
        w.need(s["active"] is not None and s["previous"]!=s["active"] and w.version(s["previous"])<=w.version(s["high_water"]),"Invalid previous version.")
    q=s["pending"]
    if q is not None:
        w.need(type(q) is dict and set(q)=={"version","stage"} and isinstance(q["stage"],str) and re.fullmatch(r"[0-9a-f]{32}",q["stage"]),"Invalid pending transaction.")
        w.version(q["version"])
        w.need(q["version"] not in (s["active"],s["previous"]),"Pending version overlaps active state.")
    return s

def mirror_enabled(root,p):
    marker=root/MIRROR_MARKER
    mirror=root/STATE_MIRROR
    present=marker.exists() or marker.is_symlink()
    companion=mirror.exists() or mirror.is_symlink()
    ident=identity(p)
    plain(root/MARKER)
    recorded=w.read_json(root/MARKER)
    mirrored=recorded=={"identity":ident,"state_format":"mirrored-v1"}
    w.need(mirrored or recorded==ident,"Managed root identity mismatch.")
    w.need(present==companion==mirrored,"Incomplete recovery record.")
    if present:
        plain(marker);plain(mirror)
        w.need(w.read_json(marker)==identity(p),"State recovery identity mismatch.")
    return mirrored


def state_read(root,p):
    s=read_state_file(root/STATE,p)
    if mirror_enabled(root,p):
        w.need(read_state_file(root/STATE_MIRROR,p)==s,
               "State copies disagree; explicit state recovery required.")
    return s


def state_write(root,p,s):
    # Mirror is the latest recorded intent. A crash between the two atomic
    # writes stops normal launch/update instead of silently lowering high-water.
    state_read(root,p)
    if mirror_enabled(root,p):
        atomic_json(root/STATE_MIRROR,s)
    atomic_json(root/STATE,s)


def recover_state(root,p,*,confirm=False):
    w.need(confirm is True and p["update_adapter"]=="offline-fixture",
           "Explicit offline state recovery required.")
    root=validated_root(root,p)
    with locked(root):
        w.need(mirror_enabled(root,p),"No recorded state mirror; refuse to guess.")
        s=read_state_file(root/STATE_MIRROR,p)
        target=root/STATE
        # Never treat a link or unexpected object as a corrupt JSON file.
        if target.exists() or target.is_symlink():
            plain(target)
        try:
            prior=read_state_file(target,p)
        except (FileNotFoundError,ValueError,UnicodeError):
            prior=None
        if prior is not None:
            w.need(w.version(s["high_water"] or "0.0.0")>=w.version(prior["high_water"] or "0.0.0"),
                   "Recovery would lower recorded high-water.")
        # Verify recorded referenced payloads, not merely directory names.
        # A valid pending record is preserved; cleanup remains a separate
        # explicit action. No new version is trusted by this operation.
        w.need(s["active"] is not None,"No accepted active version in mirror.")
        verify_version(root,p,s["active"])
        if s["previous"]: verify_version(root,p,s["previous"])
        # Every retained version above the mirror high-water must be its
        # exact pending transaction, otherwise history is inconsistent.
        for child in (root/"versions").iterdir():
            plain(child,True)
            v=w.version(child.name)
            if v>w.version(s["high_water"]):
                w.need(s["pending"] is not None and child.name==s["pending"]["version"],
                       "Version history exceeds recovery high-water.")
        if prior!=s:
            atomic_json(target,s)
        return state_read(root,p)


def check_tree(folder,receipt,p):
    plain(folder,True)
    w.need(type(receipt) is dict and set(receipt)=={"identity","version","manifest_sha256","files"} and receipt["identity"]==identity(p),"Invalid receipt.")
    w.version(receipt["version"])
    w.need(isinstance(receipt["manifest_sha256"],str) and re.fullmatch("[0-9a-f]{64}",receipt["manifest_sha256"]),"Invalid receipt digest.")
    files=receipt["files"]
    w.need(type(files) is dict and 0<len(files)<=w.MAX_FILES and p["exe"] in files,"Invalid file receipt.")
    actual=set()
    for current,dirs,names in os.walk(folder,followlinks=False):
        current=Path(current);plain(current,True)
        for name in dirs: plain(current/name,True)
        for name in names:
            path=current/name;plain(path)
            relative=path.relative_to(folder).as_posix()
            if relative=="receipt.json": continue
            w.need(relative in files and digest_file(path)==files[relative],"Managed file changed or unexpected.")
            actual.add(relative)
    w.need(actual==set(files),"Managed file missing.")
    return folder/p["exe"]

def verify_version(root,p,ver):
    w.version(ver)
    folder=root/"versions"/ver
    plain(folder,True);plain(folder/"receipt.json")
    with (folder/"receipt.json").open("rb") as f: raw=f.read(MAX_RECEIPT+1)
    w.need(len(raw)<=MAX_RECEIPT,"Receipt too large.")
    receipt=json.loads(raw.decode("utf-8"),object_pairs_hook=w.pairs)
    w.need(receipt.get("version")==ver,"Receipt version mismatch.")
    return check_tree(folder,receipt,p)

def recovery_owned_version(root,p,ver):
    """Recognize a damaged owned version without trusting or executing its bytes.
    The local receipt is ownership metadata, not authority to accept a new
    package. Reject missing/invalid receipt, unknown paths and all links.
    """
    w.version(ver)
    folder=root/"versions"/ver
    plain(folder,True);plain(folder/"receipt.json")
    with (folder/"receipt.json").open("rb") as stream:
        raw=stream.read(MAX_RECEIPT+1)
    w.need(len(raw)<=MAX_RECEIPT,"Receipt too large.")
    receipt=json.loads(raw.decode("utf-8"),object_pairs_hook=w.pairs)
    w.need(type(receipt) is dict and set(receipt)=={"identity","version","manifest_sha256","files"} and
           receipt["identity"]==identity(p) and receipt["version"]==ver,"Invalid recovery ownership receipt.")
    w.need(isinstance(receipt["manifest_sha256"],str) and re.fullmatch("[0-9a-f]{64}",receipt["manifest_sha256"]),
           "Invalid recovery receipt digest.")
    files=receipt["files"]
    w.need(type(files) is dict and 0<len(files)<=w.MAX_FILES and p["exe"] in files,"Invalid recovery file receipt.")
    spellings={}
    directories=set()
    for name,digest in files.items():
        w.need(isinstance(name,str) and 0<len(name)<=240 and isinstance(digest,str) and
               re.fullmatch("[0-9a-f]{64}",digest),"Invalid recovery file record.")
        parts=name.split("/")
        w.need(len(parts)<=24 and parts[0].casefold()!="receipt.json","Invalid recovery path.")
        for part in parts: w.safe_component(part)
        for i in range(1,len(parts)+1):
            prefix="/".join(parts[:i])
            w.need(spellings.setdefault(prefix.casefold(),prefix)==prefix,"Case-colliding recovery paths.")
            if i<len(parts): directories.add(prefix)
    w.need(not (set(files)&directories),"Recovery file/directory collision.")
    actual=set()
    healthy=True
    def fail(error):
        raise error
    for current,dirs,names in os.walk(folder,followlinks=False,onerror=fail):
        current=Path(current);plain(current,True)
        for name in dirs:
            path=current/name;plain(path,True)
            w.need(path.relative_to(folder).as_posix() in directories,"Unknown recovery directory.")
        for name in names:
            path=current/name;plain(path)
            relative=path.relative_to(folder).as_posix()
            if relative=="receipt.json": continue
            w.need(relative in files,"Unknown recovery file.")
            actual.add(relative)
            if digest_file(path)!=files[relative]: healthy=False
    return healthy and actual==set(files)


def manifest_from_trust(path,expected):
    w.need(isinstance(expected,str) and re.fullmatch("[0-9a-f]{64}",expected),"Independent manifest SHA256 required.")
    plain(Path(path))
    with Path(path).open("rb") as stream: raw=stream.read(65537)
    w.need(len(raw)<=65536 and hashlib.sha256(raw).hexdigest()==expected,"Manifest trust digest mismatch.")
    m=json.loads(raw.decode("utf-8"),object_pairs_hook=w.pairs)
    w.strict(m,w.MANIFEST_KEYS)
    return m

def apply(root,p,manifest_path,archive,*,trusted_manifest_sha256,confirm=False,health=None,recovery_upgrade=False):
    w.need(confirm is True and callable(health),"Explicit approval and isolated app health adapter required.")
    w.need(p["rollback_policy"]=="compatible","Data migration requires a separate adapter.")
    root=validated_root(root,p)
    with locked(root):
        s=state_read(root,p)
        w.need(s["pending"] is None,"Recover interrupted update first.")
        fallback=s["active"]
        if s["active"]:
            if recovery_upgrade:
                w.need(p["update_adapter"]=="offline-fixture","Recovery upgrade is offline evaluation only.")
                if not recovery_owned_version(root,p,s["active"]):
                    # Keep the damaged version on disk, never use it as the
                    # rollback destination. A known healthy previous is retained.
                    fallback=s["previous"]
            else:
                verify_version(root,p,s["active"])
        if s["previous"]: verify_version(root,p,s["previous"])
        m=manifest_from_trust(manifest_path,trusted_manifest_sha256)
        for k in ("app_id","architecture","channel","version"): w.need(m[k]==p[k],"Manifest/profile mismatch.")
        w.need(w.version(p["version"])>w.version(s["high_water"] or "0.0.0"),"Not above accepted high-water mark.")
        w.need(w.safe_component(m["filename"])==Path(archive).name and m["filename"].endswith(".zip"),"Archive filename mismatch.")
        w.need(type(m["size"]) is int and 0<m["size"]<=w.MAX_ZIP,"Invalid size.")
        w.need(isinstance(m["sha256"],str) and re.fullmatch("[0-9a-f]{64}",m["sha256"]),"Invalid archive digest.")
        final=root/"versions"/p["version"]
        w.need(not final.exists() and not final.is_symlink(),"Version folder already exists.")
        plain(Path(archive))
        with Path(archive).open("rb") as stream:
            size,digest=w.sha256_stream(stream)
            w.need(size==m["size"] and digest==m["sha256"],"Archive integrity mismatch.")
            stream.seek(0)
            with zipfile.ZipFile(stream) as z:
                w.inspect_zip(z,p["exe"])
                w.need(not any(n.split("/")[0].casefold()=="receipt.json" for n in z.namelist()),"Reserved receipt path.")
                stage_id=uuid.uuid4().hex
                pending=dict(s,pending={"version":p["version"],"stage":stage_id})
                state_write(root,p,pending)
                folder=root/"staging"/stage_id
                folder.mkdir()
                files={}
                for info in z.infolist():
                    target=folder.joinpath(*info.filename.rstrip("/").split("/"))
                    if info.is_dir(): target.mkdir(parents=True,exist_ok=True);continue
                    target.parent.mkdir(parents=True,exist_ok=True)
                    total=0;h=hashlib.sha256()
                    with z.open(info) as src,target.open("xb") as out:
                        for chunk in iter(lambda:src.read(1024*1024),b""):
                            total+=len(chunk);w.need(total<=info.file_size,"Expanded size mismatch.")
                            h.update(chunk);out.write(chunk)
                    w.need(total==info.file_size,"Expanded size mismatch.")
                    files[info.filename]=h.hexdigest()
                receipt={"identity":identity(p),"version":p["version"],"manifest_sha256":trusted_manifest_sha256,"files":files}
                atomic_json(folder/"receipt.json",receipt)
                check_tree(folder,receipt,p)
                # Health adapter runs ONLY after package trust and integrity checks.
                # It must use isolated data and have its own bounded timeout.
                w.need(health(folder/p["exe"]) is True,"Health check failed; old version remains active.")
                check_tree(folder,receipt,p)
                w.need(state_read(root,p)==pending,"State changed during update.")
                folder.rename(final)
                state_write(root,p,dict(s,active=p["version"],previous=fallback,pending=None,high_water=p["version"]))
        return state_read(root,p)

def recover(root,p,*,confirm=False,recovery_upgrade=False):
    w.need(confirm is True,"Explicit recovery confirmation required.")
    root=validated_root(root,p)
    with locked(root):
        s=state_read(root,p)
        if s["active"]:
            if recovery_upgrade:
                w.need(p["update_adapter"]=="offline-fixture","Recovery is offline evaluation only.")
                recovery_owned_version(root,p,s["active"])
            else:
                verify_version(root,p,s["active"])
        if s["previous"]: verify_version(root,p,s["previous"])
        q=s["pending"]
        if q is None: return s
        # A crash after promotion but before state commit leaves a non-active
        # version. Move it to a new quarantine name; never activate or delete it.
        final=root/"versions"/q["version"]
        if final.exists() or final.is_symlink():
            plain(final,True)
            final.rename(root/"staging"/("orphan-"+uuid.uuid4().hex))
        # Incomplete staging directories stay untouched for manual inspection.
        state_write(root,p,dict(s,pending=None))
        return state_read(root,p)

def rollback(root,p,*,confirm=False):
    w.need(confirm is True and p["rollback_policy"]=="compatible","Rollback requires explicit approval and compatible data.")
    root=validated_root(root,p)
    with locked(root):
        s=state_read(root,p)
        w.need(s["pending"] is None and s["active"] and s["previous"],"Rollback unavailable.")
        verify_version(root,p,s["active"]);verify_version(root,p,s["previous"])
        state_write(root,p,dict(s,active=s["previous"],previous=s["active"]))
        return state_read(root,p)

@contextmanager
def launch_entry(root,p):
    """Hold the same lock for the whole app process lifetime.
    Adapter must wait for the actual app process, not a detached child.
    """
    root=validated_root(root,p)
    with locked(root):
        s=state_read(root,p)
        w.need(s["active"] is not None,"No active version.")
        # An interrupted update cannot affect the old active version.
        yield verify_version(root,p,s["active"])
