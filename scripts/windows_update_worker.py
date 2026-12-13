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
import windows_maintenance as maintenance
import windows_fixed_runtime as fixed

def reset_dll_directory():
    # A frozen Windows worker must not lend its extracted DLL directory to
    # independently built child applications.
    if os.name=="nt" and getattr(sys,"frozen",False):
        import ctypes
        if not ctypes.windll.kernel32.SetDllDirectoryW(None):
            raise OSError("Cannot reset frozen DLL directory.")

def bootstrap(root,p,manifest,archive,digest,*,confirm=False,mirrored=False):
    w.need(confirm is True,"Explicit bootstrap approval required.")
    root=Path(root).absolute()
    m=core.manifest_from_trust(manifest,digest)
    for key in ("app_id","architecture","channel","version"):
        w.need(m[key]==p[key],"Bootstrap manifest/profile mismatch.")
    # New dedicated parent only; no overwrite or implicit migration.
    if not root.parent.exists():
        core.path_root(root.parent).mkdir()
    core.plain(root.parent,True)
    if not root.exists() and not root.is_symlink():
        core.initialize(root,p,mirrored=mirrored)
    root=core.validated_root(root,p)
    with core.locked(root):
        state=core.state_read(root,p)
        w.need(state["pending"] is None,"Recover interrupted update first.")
        if state["active"]:
            core.verify_version(root,p,state["active"])
            if state["previous"]: core.verify_version(root,p,state["previous"])
            return state  # Reinstall must not reset accepted version or rollback.
    return core.apply(root,p,manifest,archive,trusted_manifest_sha256=digest,confirm=True,health=smoke)

def smoke(exe, timeout=30):
    # No credentials inherited; the cooperating app must respect the isolated
    # data path. This does not constrain a malicious executable's OS access.
    with tempfile.TemporaryDirectory(prefix="af-smoke-") as t:
        env={k:v for k,v in os.environ.items() if k.upper() in {"SYSTEMROOT","WINDIR","SYSTEMDRIVE","COMSPEC","LANG","PATH","PATHEXT"}}
        for key in ("TEMP","TMP","LOCALAPPDATA","APPDATA","USERPROFILE","HOME","AF_WINDOWS_SMOKE_DATA_ROOT"):
            env[key]=t
        reset_dll_directory()
        result=subprocess.run([str(exe),"--af-update-smoke"],cwd=t,env=env,
                              capture_output=True,timeout=timeout,check=False)
        return result.returncode==0 and result.stdout.strip()==b"AF-WINDOWS-SMOKE-OK"

def launch(root,p):
    with core.launch_entry(root,p) as exe:
        # Hold the shared lock until this actual child exits. The app must not
        # detach from this process; an independent update worker runs after exit.
        reset_dll_directory()
        return subprocess.run([str(exe)],cwd=exe.parent,check=False).returncode

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile",type=Path,required=True)
    parser.add_argument("--managed-root",type=Path,required=True)
    subs=parser.add_subparsers(dest="command",required=True)
    for name in ("initialize","recover","rollback"):
        s=subs.add_parser(name);s.add_argument("--confirm",action="store_true")
    for name in ("apply","bootstrap","repair"):
        a=subs.add_parser(name)
        a.add_argument("--manifest",type=Path,required=True)
        a.add_argument("--archive",type=Path,required=True)
        a.add_argument("--trusted-manifest-sha256",required=True)
        a.add_argument("--confirm",action="store_true")
        if name=="bootstrap": a.add_argument("--state-recovery",action="store_true")
    a=subs.add_parser("maintain")
    a.add_argument("--operation", choices=("repair","update","rollback","recover","restore-state","uninstall",
                                           "restore-receipt","backup-uninstaller","restore-uninstaller"), required=True)
    a.add_argument("--install-root", type=Path, required=True)
    a.add_argument("--bundle-root", type=Path, required=True)
    a.add_argument("--runtime-sha256", required=True)
    a.add_argument("--uninstall-silent", action="store_true")
    a.add_argument("--manifest", type=Path, required=True)
    a.add_argument("--archive", type=Path, required=True)
    a.add_argument("--trusted-manifest-sha256", required=True)
    a.add_argument("--confirm", action="store_true")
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
        elif args.command=="bootstrap":
            result=bootstrap(root,p,args.manifest,args.archive,args.trusted_manifest_sha256,confirm=args.confirm,mirrored=args.state_recovery)
        elif args.command=="apply":
            result=core.apply(root,p,args.manifest,args.archive,
                              trusted_manifest_sha256=args.trusted_manifest_sha256,
                              confirm=args.confirm,health=smoke)
        elif args.command=="repair":
            result=maintenance.repair(root,p,args.manifest,args.archive,
                                      trusted_manifest_sha256=args.trusted_manifest_sha256,
                                      confirm=args.confirm,health=smoke)
        elif args.command=="maintain":
            w.need(args.confirm, "Explicit maintenance approval required.")
            install=fixed.registered_install(p,root,args.install_root)
            root=core.validated_root(root,p)
            # Validate all fixed paths before payload writes. The Setup mutex
            # excludes other Setup instances; each phase shares the core lock.
            # A completed payload update with incomplete runtime restoration
            # can be retried using the exact same trusted package.
            if args.operation=="restore-state":
                result=core.recover_state(root,p,confirm=True)
                print(json.dumps(result,ensure_ascii=True,sort_keys=True))
                return 0
            if args.operation=="restore-receipt":
                result=maintenance.repair(root,p,args.manifest,args.archive,
                                          trusted_manifest_sha256=args.trusted_manifest_sha256,
                                          confirm=True,health=smoke,restore_receipt=True)
                print(json.dumps(result,ensure_ascii=True,sort_keys=True))
                return 0
            if args.operation in ("backup-uninstaller","restore-uninstaller"):
                with core.locked(root):
                    result=fixed.maintain_uninstaller(
                        root,install,p,restore_backup=args.operation=="restore-uninstaller")
                print(json.dumps(result,ensure_ascii=True,sort_keys=True))
                return 0
            if args.operation=="uninstall":
                # No app/active-state launch is required. Do not reset a damaged
                # managed state; the standard uninstaller preserves it.
                with core.locked(root):
                    exe=fixed.verified_uninstaller(install,p)
                    reset_dll_directory()
                    options=["/NORESTART"]
                    if args.uninstall_silent:
                        options.extend(["/VERYSILENT","/SUPPRESSMSGBOXES"])
                    rc=subprocess.run([str(exe),*options],cwd=install,check=False).returncode
                    w.need(rc==0,"Registered uninstall failed or was cancelled.")
                return 0
            with core.locked(root):
                state=core.state_read(root,p)
                if args.operation in ("repair","update"):
                    fixed.preflight(install,args.bundle_root,p,args.runtime_sha256)
            if args.operation=="recover":
                result=core.recover(root,p,confirm=True,recovery_upgrade=True)
            elif args.operation=="rollback":
                result=core.rollback(root,p,confirm=True)
            else:
                if args.operation=="update" and state["active"]!=p["version"]:
                    core.apply(root,p,args.manifest,args.archive,
                               trusted_manifest_sha256=args.trusted_manifest_sha256,
                               confirm=True,health=smoke,recovery_upgrade=True)
                else:
                    # Also permits an interrupted update to finish without
                    # resetting high-water; original receipt must match.
                    maintenance.repair(root,p,args.manifest,args.archive,
                                       trusted_manifest_sha256=args.trusted_manifest_sha256,
                                       confirm=True,health=smoke)
                with core.locked(root):
                    state=core.state_read(root,p)
                    w.need(state["pending"] is None and state["active"]==p["version"],
                           "State changed before fixed runtime restoration.")
                    core.verify_version(root,p,p["version"])
                    count=fixed.restore(install,args.bundle_root,p,args.runtime_sha256)
                    result={"status":"maintained","version":p["version"],"runtime_restored":count}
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
