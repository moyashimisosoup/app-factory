"""Offline update worker/launcher candidate for apps implementing the AF smoke contract.
The embedding application must package Python/dependencies itself, protect its
trusted profile/digest and supply a smoke mode that uses only temporary data.
This is not a sandbox or a signature provider.
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import windows_dist as w
import windows_update_core as core

def smoke(exe, timeout=30):
    # No credentials inherited; the cooperating app must respect the isolated
    # data path. This does not constrain a malicious executable's OS access.
    with tempfile.TemporaryDirectory(prefix="af-smoke-") as t:
        env={k:v for k,v in os.environ.items() if k.upper() in {"SYSTEMROOT","WINDIR","SYSTEMDRIVE","COMSPEC","LANG","PATH","PATHEXT"}}
        for key in ("TEMP","TMP","LOCALAPPDATA","APPDATA","USERPROFILE","HOME","AF_WINDOWS_SMOKE_DATA_ROOT"):
            env[key]=t
        result=subprocess.run([str(exe),"--af-update-smoke"],cwd=t,env=env,
                              capture_output=True,timeout=timeout,check=False)
        return result.returncode==0 and result.stdout.strip()==b"AF-WINDOWS-SMOKE-OK"

def launch(root,p):
    with core.launch_entry(root,p) as exe:
        # Hold the shared lock until this actual child exits. The app must not
        # detach from this process; an independent update worker runs after exit.
        return subprocess.run([str(exe)],cwd=exe.parent,check=False).returncode

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile",type=Path,required=True)
    parser.add_argument("--managed-root",type=Path,required=True)
    subs=parser.add_subparsers(dest="command",required=True)
    for name in ("initialize","recover","rollback"):
        s=subs.add_parser(name);s.add_argument("--confirm",action="store_true")
    a=subs.add_parser("apply")
    a.add_argument("--manifest",type=Path,required=True)
    a.add_argument("--archive",type=Path,required=True)
    a.add_argument("--trusted-manifest-sha256",required=True)
    a.add_argument("--confirm",action="store_true")
    subs.add_parser("launch")
    subs.add_parser("status")
    args=parser.parse_args(argv)
    try:
        p=w.read_json(args.profile)
        w.validate_profile(p)
        root=args.managed_root
        if args.command=="initialize":
            w.need(args.confirm,"Explicit initialization approval required.")
            core.initialize(root,p)
            result={"status":"initialized"}
        elif args.command=="apply":
            result=core.apply(root,p,args.manifest,args.archive,
                              trusted_manifest_sha256=args.trusted_manifest_sha256,
                              confirm=args.confirm,health=smoke)
        elif args.command=="recover": result=core.recover(root,p,confirm=args.confirm)
        elif args.command=="rollback": result=core.rollback(root,p,confirm=args.confirm)
        elif args.command=="launch": return launch(root,p)
        else:
            root=core.validated_root(root,p)
            with core.locked(root): result=core.state_read(root,p)
        print(json.dumps(result,ensure_ascii=True,sort_keys=True))
        return 0
    except (ValueError,OSError,RuntimeError,TypeError,subprocess.SubprocessError) as e:
        # Do not dump user paths, environment, child output or secret values.
        print("AF-Windows operation failed; inspect status and recover explicitly.",file=sys.stderr)
        return 2

if __name__=="__main__":
    raise SystemExit(main())
