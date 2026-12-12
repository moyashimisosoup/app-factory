"""Render a synthetic Inno Setup adapter, never invoke a compiler here.
Evaluation-only: validated profile + explicit synthetic build file allowlist. No production deployment.
"""
import argparse
from pathlib import Path
import windows_dist as w
import build_windows_package as package
import windows_update_core as core

def render(profile, output, *, build_root=None, allowlist=None, bootstrap_sha256=None):
    w.validate_profile(profile)
    w.need(profile["update_adapter"]=="offline-fixture","Fixture only.")
    output=Path(output)
    # Inno preprocessor literals must never contain directives, quotes or path separators.
    for k in ("display_name","publisher"):
        w.need(all(ch not in profile[k] for ch in "#;\\$%") ,"Unsafe installer metadata.")
    fields={"APP_ID":profile["app_id"],"GUID":profile["installer_guid"],"APP_NAME":profile["display_name"],"PUBLISHER":profile["publisher"],"EXE":profile["exe"],"VERSION":profile["version"],"DESKTOP_FLAGS":"" if profile["desktop_default"] else "Flags: unchecked"}
    w.need((build_root is None)==(allowlist is None),"Supply build root and allowlist together.")
    if build_root is None:
        names=[profile["exe"]]
    else:
        _,entries=package.validate_inputs(profile,build_root,allowlist)
        names=[name for name,_,_ in entries]
    lines=[]
    for name in names:
        parts=name.split("/")
        w.need(not any(part.casefold().startswith("unins") for part in parts),"Reserved installer-owned path.")
        source="\\".join(parts)
        dest="{app}"+("\\"+"\\".join(parts[:-1]) if len(parts)>1 else "")
        lines.append('Source: "{#PublishDir}\\'+source+'"; DestDir: "'+dest+'"; Flags: ignoreversion')
    fields["FILES"]="\n".join(lines)
    fields["VERSION_COMMAS"]=profile["version"].replace(".",",")
    fields["UNINSTALL_RECEIPT_REGISTRY"]=""
    fields["UNINSTALL_RECEIPT_CODE"]=""
    fields["UNINSTALL_RECEIPT_VARS"]=""
    if "af-runtime-receipt.json" in names:
        fields["UNINSTALL_RECEIPT_VARS"]=", UninstallExe, UninstallData, UninstallMsg, MsgDigest"
        fields["UNINSTALL_RECEIPT_REGISTRY"]="Root: HKCU; Subkey: \"Software\\AppFactoryApps\\@@APP_ID@@\"; ValueType: string; ValueName: \"AFUninstallPath\"; ValueData: \"\"; Flags: uninsdeletevalue\nRoot: HKCU; Subkey: \"Software\\AppFactoryApps\\@@APP_ID@@\"; ValueType: string; ValueName: \"AFUninstallExeSha256\"; ValueData: \"\"; Flags: uninsdeletevalue\nRoot: HKCU; Subkey: \"Software\\AppFactoryApps\\@@APP_ID@@\"; ValueType: string; ValueName: \"AFUninstallDataSha256\"; ValueData: \"\"; Flags: uninsdeletevalue\nRoot: HKCU; Subkey: \"Software\\AppFactoryApps\\@@APP_ID@@\"; ValueType: string; ValueName: \"AFUninstallMsgSha256\"; ValueData: \"\"; Flags: uninsdeletevalue".replace("@@APP_ID@@",profile["app_id"])+"\n"
        fields["UNINSTALL_RECEIPT_CODE"]="\n  if CurStep=ssDone then begin\n    try\n      UninstallExe := ExpandConstant('{uninstallexe}');\n      UninstallData := ChangeFileExt(UninstallExe,'.dat');\n      UninstallMsg := ChangeFileExt(UninstallExe,'.msg');\n      MsgDigest := '';\n      if FileExists(UninstallMsg) then MsgDigest := Lowercase(GetSHA256OfFile(UninstallMsg));\n      if FileExists(UninstallExe) and FileExists(UninstallData) then begin\n        if not RegWriteStringValue(HKCU,'Software\\AppFactoryApps\\@@APP_ID@@','AFUninstallExeSha256',Lowercase(GetSHA256OfFile(UninstallExe))) then Exit;\n        if not RegWriteStringValue(HKCU,'Software\\AppFactoryApps\\@@APP_ID@@','AFUninstallDataSha256',Lowercase(GetSHA256OfFile(UninstallData))) then Exit;\n        if not RegWriteStringValue(HKCU,'Software\\AppFactoryApps\\@@APP_ID@@','AFUninstallMsgSha256',MsgDigest) then Exit;\n        if not RegWriteStringValue(HKCU,'Software\\AppFactoryApps\\@@APP_ID@@','AFUninstallPath',UninstallExe) then Exit;\n      end;\n    except\n      Log('Independent uninstall receipt unavailable; standard uninstall remains available.');\n    end;\n  end;".replace("@@APP_ID@@",profile["app_id"])
    fields["BOOTSTRAP_CODE"]=""
    if bootstrap_sha256 is not None:
        required={"af-update-worker.exe","app-dist.json","initial/manifest.json","initial/"+profile["app_id"]+"-update.zip"}
        w.need(build_root is not None and required.issubset(names),"Bootstrap files not included.")
        root=Path(build_root)
        app=w.read_json(root/"app-dist.json")
        w.validate_profile(app)
        for key in ("app_id","installer_guid","architecture","version","channel","data_schema","rollback_policy","signing_policy"):
            w.need(app[key]==profile[key],"Installer/bootstrap profile mismatch.")
        m=core.manifest_from_trust(root/"initial/manifest.json",bootstrap_sha256)
        w.inspect_package(app,m,root/"initial"/(profile["app_id"]+"-update.zip"),"0.0.0")
        args='--profile "{app}\\app-dist.json" --managed-root "{localappdata}\\'+profile["app_id"]+'\\managed" bootstrap --manifest "{app}\\initial\\manifest.json" --archive "{app}\\initial\\'+profile["app_id"]+'-update.zip" --trusted-manifest-sha256 '+bootstrap_sha256+' --confirm'
        if "af-runtime-receipt.json" in names: args+=" --state-recovery"
        fields["BOOTSTRAP_CODE"]="  if CurStep=ssPostInstall then begin\n    if not Exec(ExpandConstant('{app}\\af-update-worker.exe'), ExpandConstant('"+args+"'), ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, BootstrapExit) then RaiseException('Bootstrap could not start. Existing data retained.');\n    if BootstrapExit<>0 then RaiseException('Bootstrap failed. Existing data retained; inspect recovery status.');\n  end;"
    template=(Path(__file__).resolve().parents[1]/"templates/windows-distribution/fixture.iss.tpl").read_text(encoding="utf-8")
    for k,v in fields.items(): template=template.replace("@@"+k+"@@",v)
    if "af-runtime-receipt.json" in names:
        # The unified entry supports only the standard registered location.
        template=template.replace("DisableDirPage=no","DisableDirPage=yes")
        old="  if not InTree(P,ExpandConstant('{localappdata}\\Programs')) then Exit;"
        new="  if P<>Canon(ExpandConstant('{localappdata}\\Programs\\"+profile["app_id"]+"')) then Exit;"
        w.need(template.count(old)==1,"Default-path gate template changed; review required.")
        template=template.replace(old,new,1)
    w.need("@@" not in template,"Unresolved placeholder.")
    with output.open("x",encoding="utf-8-sig") as out: out.write(template)
    return output

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("profile",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--build-root",type=Path)
    p.add_argument("--allowlist",type=Path)
    p.add_argument("--bootstrap-sha256")
    args=p.parse_args()
    render(w.read_json(args.profile),args.output,build_root=args.build_root,allowlist=w.read_json(args.allowlist) if args.allowlist else None,bootstrap_sha256=args.bootstrap_sha256)
