"""Hosted Windows only: compile and run our own synthetic A/B executables.
No downloaded executable is run. No user app or user data is involved.
"""
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import zipfile
import windows_dist as w
import windows_lifecycle as lifecycle

def main():
    if os.name!="nt" or not os.environ.get("RUNNER_TEMP"):
        raise RuntimeError("Hosted Windows fixture required.")
    p=w.read_json(Path(__file__).resolve().parents[1]/"templates/windows-distribution/app-dist.example.json")
    compiler=Path(os.environ["WINDIR"])/"Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"],prefix="af-version-ci-") as t:
        base=Path(t)
        root=lifecycle.initialize(base/"fixture",p)
        canary=root/"data"/"canary.txt"
        canary.write_bytes(b"fictional data")
        def run_version(expected):
            state=lifecycle.read_state(root,p)
            exe=root/"versions"/state["active"]/p["exe"]
            result=subprocess.run([str(exe)],capture_output=True,text=True,timeout=15,check=True)
            assert result.stdout.strip()==expected
        def stage(ver,ok=True):
            profile=dict(p,version=ver)
            folder=base/("build-"+ver)
            folder.mkdir()
            source=folder/"Sample.cs"
            source.write_text('public class Sample { public static int Main() { System.Console.WriteLine("'+ver+'"); return 0; } }',encoding="utf-8")
            exe=folder/p["exe"]
            subprocess.run([str(compiler),"/nologo","/target:exe","/out:"+str(exe),str(source)],check=True,timeout=30)
            archive=folder/"update.zip"
            with zipfile.ZipFile(archive,"w") as z: z.write(exe,arcname=p["exe"])
            raw=archive.read_bytes()
            manifest=dict(schema_version=1,app_id=p["app_id"],architecture=p["architecture"],channel=p["channel"],version=ver,filename=archive.name,size=len(raw),sha256=hashlib.sha256(raw).hexdigest())
            expected_digest=hashlib.sha256(exe.read_bytes()).hexdigest()
            def health(dest):
                candidate=dest/p["exe"]
                # Only run the exact fixture binary compiled in this job.
                if hashlib.sha256(candidate.read_bytes()).hexdigest()!=expected_digest: return False
                result=subprocess.run([str(candidate)],capture_output=True,text=True,timeout=15,check=True)
                return ok and result.stdout.strip()==ver
            return lifecycle.stage(root,profile,manifest,archive,confirm=True,health=health)
        stage("0.1.0");run_version("0.1.0")
        stage("0.2.0");run_version("0.2.0")
        lifecycle.rollback(root,p,confirm=True);run_version("0.1.0")
        try:
            stage("0.3.0",False)
            raise AssertionError("Failed health check accepted")
        except w.ValidationError:
            pass
        run_version("0.1.0")
        assert (root/"versions/0.2.0"/p["exe"]).exists()
        assert canary.read_bytes()==b"fictional data"
        print("Compiled synthetic A -> B -> A, failed C stays inactive, data and B retained: PASS")

if __name__=="__main__":
    main()
