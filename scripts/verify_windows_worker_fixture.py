"""Hosted Windows: two independent compiled fixture apps use the same worker.
No downloaded executable, user data, credentials or production distribution.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import windows_dist as w
import build_windows_package as pack
import windows_update_core as core

def main():
    if os.name!="nt" or not os.environ.get("RUNNER_TEMP"):
        raise RuntimeError("Hosted Windows required")
    here=Path(__file__).resolve().parent
    example=w.read_json(here.parent/"templates/windows-distribution/app-dist.example.json")
    compiler=Path(os.environ["WINDIR"])/"Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"],prefix="af-worker-ci-") as t:
        base=Path(t)
        for p in (example,dict(example,app_id="second-desktop",exe="Second.exe",installer_guid="659c221e-f056-4e2c-9f67-2aacd89d99fa")):
            home=base/p["app_id"];home.mkdir()
            managed=home/"managed"
            data=home/"user-data";data.mkdir()
            canary=data/"keep.txt";canary.write_bytes(b"fictional data")
            def invoke(profile,command,*args,expected=0):
                path=home/"profile.json"
                path.write_text(json.dumps(profile),encoding="utf-8")
                r=subprocess.run([sys.executable,str(here/"windows_update_worker.py"),"--profile",str(path),"--managed-root",str(managed),command,*map(str,args)],capture_output=True,text=True,timeout=60)
                assert r.returncode==expected,(command,r.returncode,r.stderr)
                return r.stdout.strip()
            def build(ver,good=True):
                profile=dict(p,version=ver)
                srcdir=home/("build-"+ver);srcdir.mkdir()
                source=srcdir/"Sample.cs"
                # Only this compiled fixture uses the smoke contract.
                smoke="AF-WINDOWS-SMOKE-OK" if good else "BAD"
                code='public class Sample { public static int Main(string[] args) { if(args.Length==1 && args[0]=="--af-update-smoke") { System.Console.WriteLine("'+smoke+'"); return 0; } System.Console.WriteLine("'+ver+'"); return 0; } }'
                source.write_text(code,encoding="utf-8")
                subprocess.run([str(compiler),"/nologo","/target:exe","/out:"+str(srcdir/profile["exe"]),str(source)],check=True,timeout=30)
                output=home/("package-"+ver)
                pack.build(profile,srcdir,[profile["exe"]],output)
                manifest=output/"manifest.json"
                m=w.read_json(manifest)
                return profile,manifest,output/m["filename"],core.digest_file(manifest)
            def apply(bundle,expected=0):
                profile,m,z,d=bundle
                return invoke(profile,"apply","--manifest",m,"--archive",z,"--trusted-manifest-sha256",d,"--confirm",expected=expected)
            invoke(p,"initialize","--confirm")
            a=build("0.1.0");b=build("0.2.0");bad=build("0.3.0",False)
            apply(a);assert invoke(p,"launch")=="0.1.0"
            apply(b);assert invoke(p,"launch")=="0.2.0"
            # Run a fresh worker process against a damaged installed executable.
            (managed/"versions"/"0.2.0"/p["exe"]).write_bytes(b"damaged")
            invoke(p,"launch",expected=2)
            profile,m,z,d=b
            result=json.loads(invoke(profile,"repair","--manifest",m,"--archive",z,"--trusted-manifest-sha256",d,"--confirm"))
            assert result["restored_files"]==1 and invoke(p,"launch")=="0.2.0"
            invoke(p,"rollback","--confirm");assert invoke(p,"launch")=="0.1.0"
            apply(bad,expected=2);assert invoke(p,"launch")=="0.1.0"
            invoke(p,"recover","--confirm")
            assert json.loads(invoke(p,"status"))["pending"] is None
            assert canary.read_bytes()==b"fictional data"
            assert (managed/"versions"/"0.2.0"/p["exe"]).is_file()
        print("Two independent compiled apps: shared worker A/B/rollback/failed update/recovery/data PASS")
if __name__=="__main__":
    main()
