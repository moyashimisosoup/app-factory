"""Hosted evaluation only: installed stable launcher -> common worker -> A/B/rollback.
The CI-only worker shim uses runner Python. A real app must supply a packaged,
reviewed worker executable; this test does not establish standalone deployment.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import winreg
import windows_dist as w
import windows_update_core as core
import build_windows_package as pack
import render_windows_installer as installer
import render_windows_launcher as launcher

def main():
    assert os.name=="nt" and os.environ.get("RUNNER_TEMP")
    here=Path(__file__).resolve().parent
    p=w.read_json(here.parent/"templates/windows-distribution/app-dist.example.json")
    p.update(app_id="af-installed-fixture",installer_guid="bcde3b51-b401-44cb-84f4-327dff4ad0a2",display_name="AF Installed Fixture")
    csc=Path(os.environ["WINDIR"])/"Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    iscc=Path(os.environ["ProgramFiles(x86)"])/"Inno Setup 6/ISCC.exe"
    local=Path(os.environ["LOCALAPPDATA"])
    root=local/p["app_id"]
    managed=root/"managed"
    install=local/"Programs"/"AF Installed Fixture CI"
    assert not root.exists() and not install.exists()
    root.mkdir();(root/"data").mkdir()
    canary=root/"data"/"keep.txt";canary.write_bytes(b"fixture")
    with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"],prefix="af-installed-") as t:
        base=Path(t);payload=base/"payload";payload.mkdir()
        def compile(source,dest):
            subprocess.run([str(csc),"/nologo","/target:exe","/out:"+str(dest),str(source)],check=True,timeout=30)
        # Stable C# launcher source is the real generic candidate. The worker
        # shim below is deliberately fixture-only (runner Python dependency).
        source=base/"Launcher.cs";launcher.render(p,source)
        compile(source,payload/"AFLauncher.exe")
        shim=base/"Shim.cs"
        shim_source=r'''using System; using System.Diagnostics;
class Shim {
  static string Q(string x) { if(x.IndexOf('"')>=0 || x.EndsWith("\\")) throw new ArgumentException(); return "\""+x+"\""; }
  static int Main(string[] args) { try {
    string text=Q(@@SCRIPT@@); foreach(string x in args) text+=" "+Q(x);
    var info=new ProcessStartInfo(@@PYTHON@@,text); info.UseShellExecute=false;
    using(var child=Process.Start(info)){child.WaitForExit();return child.ExitCode;}
  } catch {return 2;} }
}'''
        shim.write_text(shim_source.replace("@@SCRIPT@@",json.dumps(str(here/"windows_update_worker.py"))).replace("@@PYTHON@@",json.dumps(sys.executable)),encoding="utf-8")
        compile(shim,payload/"af-update-worker.exe")
        (payload/"app-dist.json").write_text(json.dumps(p),encoding="utf-8")
        setup_profile=dict(p,exe="AFLauncher.exe")
        iss=base/"fixture.iss"
        installer.render(setup_profile,iss,build_root=payload,allowlist=["AFLauncher.exe","af-update-worker.exe","app-dist.json"])
        out=base/"out";out.mkdir()
        subprocess.run([str(iscc),"/DPublishDir="+str(payload),"/DOutputDirPath="+str(out),str(iss)],check=True,timeout=120,capture_output=True)
        setup=out/(p["app_id"]+"-Setup.exe")
        def run_setup():
            log=base/('setup-'+str(time.time_ns())+'.log')
            result=subprocess.run([str(setup),"/VERYSILENT","/SUPPRESSMSGBOXES","/NORESTART","/LANG=japanese","/DIR="+str(install),"/TASKS=desktopicon","/LOG="+str(log)],check=False,timeout=120)
            if result.returncode:
                if log.exists(): print(log.read_text(encoding="utf-8-sig",errors="replace")[-10000:])
                raise RuntimeError("Setup failed: "+str(result.returncode))
        run_setup()
        installed_worker=install/"af-update-worker.exe"
        def worker(profile_path,command,*args,expected=0):
            result=subprocess.run([str(installed_worker),"--profile",str(profile_path),"--managed-root",str(managed),command,*map(str,args)],capture_output=True,text=True,timeout=60)
            assert result.returncode==expected,(command,result.returncode,result.stderr)
            return result.stdout.strip()
        def build(ver):
            profile=dict(p,version=ver)
            srcdir=base/("build-"+ver);srcdir.mkdir()
            src=srcdir/"Sample.cs"
            src.write_text('public class Sample { public static int Main(string[] args) { if(args.Length==1 && args[0]=="--af-update-smoke") System.Console.WriteLine("AF-WINDOWS-SMOKE-OK"); else System.Console.WriteLine("'+ver+'"); return 0; } }',encoding="utf-8")
            compile(src,srcdir/p["exe"])
            output=base/("package-"+ver);pack.build(profile,srcdir,[p["exe"]],output)
            path=base/(ver+".json");path.write_text(json.dumps(profile),encoding="utf-8")
            manifest=output/"manifest.json"
            return path,manifest,output/w.read_json(manifest)["filename"],core.digest_file(manifest)
        def apply(bundle):
            profile,manifest,archive,digest=bundle
            worker(profile,"apply","--manifest",manifest,"--archive",archive,"--trusted-manifest-sha256",digest,"--confirm")
        def launch(expected):
            result=subprocess.run([str(install/"AFLauncher.exe")],capture_output=True,text=True,check=True,timeout=30)
            assert result.stdout.strip()==expected,(expected,result.stdout)
        worker(install/"app-dist.json","initialize","--confirm")
        apply(build("0.1.0"));launch("0.1.0")
        apply(build("0.2.0"));launch("0.2.0")
        worker(install/"app-dist.json","rollback","--confirm");launch("0.1.0")
        def uninstall():
            unins=next(install.glob("unins*.exe"))
            subprocess.run([str(unins),"/VERYSILENT","/SUPPRESSMSGBOXES","/NORESTART"],check=True,timeout=120)
            # Inno's temporary uninstaller can continue after the original exe exits.
            # Do not run Setup again until all installed files and registration are gone.
            desktop=Path(os.environ["USERPROFILE"])/"Desktop"/(p["app_id"]+".lnk")
            menu=Path(os.environ["APPDATA"])/"Microsoft/Windows/Start Menu/Programs"/p["app_id"]/(p["app_id"]+".lnk")
            def registered():
                try:
                    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,"Software\\AppFactoryApps\\"+p["app_id"]) as key:
                        winreg.QueryValueEx(key,"InstallDir")
                    return True
                except FileNotFoundError:
                    return False
            for _ in range(60):
                if (not install.exists() or not any(install.iterdir())) and not registered() and not desktop.exists() and not menu.exists():
                    return
                time.sleep(1)
            raise RuntimeError("Uninstaller has not finished removing owned files and registration")
        uninstall()
        assert canary.read_bytes()==b"fixture"
        assert (managed/"versions/0.2.0"/p["exe"]).is_file()
        run_setup();launch("0.1.0")
        assert canary.read_bytes()==b"fixture"
        uninstall()
        print("Installed stable launcher -> worker -> A/B/rollback -> uninstall/reinstall and data retention: PASS")
if __name__=="__main__":
    main()
