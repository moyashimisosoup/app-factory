"""Render the evaluation registration wrapper around a reviewed fixed Setup EXE.

Reuses the existing per-user Inno fixture and its ownership checks. This is a
full offline controller wrapper, not the final small online bootstrap.
"""
from __future__ import annotations
import argparse
import hashlib
from pathlib import Path
import re
import tempfile

import render_windows_fixed_setup as fixed
import render_windows_installer as installer
import windows_dist as w
import windows_update_core as core

EXE = "AF-Online.exe"

def wrapper_profile(config, guid):
    fixed.validate(config)
    p = dict(config["profile"])
    w.need(guid != p["installer_guid"], "Separate evaluation wrapper GUID required.")
    p.update(app_id="af-eval-"+hashlib.sha256(p["app_id"].encode("ascii")).hexdigest()[:24],
             installer_guid=guid, exe=EXE, startup_default=False)
    return w.validate_profile(p)

def sub(text, old, new):
    w.need(text.count(old) == 1, "Registration adapter template changed; review required.")
    return text.replace(old, new, 1)

def render(config, guid, payload, digest, output):
    p = wrapper_profile(config, guid)
    payload = core.path_root(payload)
    core.plain(payload)
    w.need(payload.name == EXE, "Unexpected controller filename.")
    w.need(isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest),
           "Reviewed controller SHA-256 required.")
    with payload.open("rb") as f:
        size, actual = w.sha256_stream(f)
    w.need(size > 0 and actual == digest, "Controller hash mismatch.")
    with tempfile.TemporaryDirectory() as d:
        intermediate = Path(d)/"base.iss"
        installer.render(p, intermediate)
        text = intermediate.read_text(encoding="utf-8-sig")
    app = p["app_id"]
    # Use a distinct install/registry namespace. Controller policy changes
    # require explicit migration; identical-byte reinstall is supported.
    text = sub(text, "DisableDirPage=no", "DisableDirPage=yes")
    text = sub(text, 'Name: "startup"; Description: "{cm:Startup}"; Flags: unchecked\n', "")
    text = sub(text, f'Name: "{{userstartup}}\\{app}"; Filename: "{{app}}\\{EXE}"; Tasks: startup\n', "")
    text = sub(text, f'Name: "{{userprograms}}\\{app}\\{app}"; Filename: "{{app}}\\{EXE}"',
        f'Name: "{{userprograms}}\\{app}\\Launch"; Filename: "{{app}}\\{EXE}"; Parameters: "--launch"\n'
        f'Name: "{{userprograms}}\\{app}\\Update"; Filename: "{{app}}\\{EXE}"')
    text = sub(text, f'Name: "{{userdesktop}}\\{app}"; Filename: "{{app}}\\{EXE}"; Tasks: desktopicon',
        f'Name: "{{userdesktop}}\\{app}"; Filename: "{{app}}\\{EXE}"; Parameters: "--launch"; Tasks: desktopicon')
    text = sub(text, "runasoriginaluser unchecked", "runasoriginaluser")
    text = sub(text, "SafeShortcut(Link, Target: String; Registered: Boolean)",
        "SafeShortcut(Link, Target, ExpectedArgs: String; Registered: Boolean)")
    text = sub(text, "(Shortcut.Arguments='')", "(Shortcut.Arguments=ExpectedArgs)")
    text = sub(text, "  if not InTree(P,ExpandConstant('{localappdata}\\Programs')) then Exit;",
        f"  if P<>Canon(ExpandConstant('{{localappdata}}\\Programs\\{app}')) then Exit;")
    text = sub(text, f"  if not SafeShortcut(ExpandConstant('{{userdesktop}}\\{app}.lnk'),Target,Registered) then Exit;",
        f"  if not SafeShortcut(ExpandConstant('{{userdesktop}}\\{app}.lnk'),Target,'--launch',Registered) then Exit;")
    text = sub(text, f"  if not SafeShortcut(ExpandConstant('{{userstartup}}\\{app}.lnk'),Target,Registered) then Exit;\n", "")
    text = sub(text, f"  if not SafeShortcut(ExpandConstant('{{userprograms}}\\{app}\\{app}.lnk'),Target,Registered) then Exit;",
        f"  if not SafeShortcut(ExpandConstant('{{userprograms}}\\{app}\\Launch.lnk'),Target,'--launch',Registered) then Exit;\n"
        f"  if not SafeShortcut(ExpandConstant('{{userprograms}}\\{app}\\Update.lnk'),Target,'',Registered) then Exit;")
    text = sub(text, f"    if not GetPackedVersion(Target,V) then Exit;\n    if ComparePackedVersion(V,PackVersionComponents({p['version'].replace('.',',')},0))>0 then Exit;",
        f"    if not FileExists(Target) then Exit;\n    if Lowercase(GetSHA256OfFile(Target))<>'{digest}' then Exit;")
    text = sub(text, f"    Link := ExpandConstant('{{userstartup}}\\{app}.lnk');\n    if (not WizardIsTaskSelected('startup')) and SafeShortcut(Link,Target,True) then DeleteFile(Link);\n", "")
    text = sub(text, "SafeShortcut(Link,Target,True)", "SafeShortcut(Link,Target,'--launch',True)")
    text = sub(text, "  end;\n\nend;\nprocedure InitializeUninstallProgressForm;",
        f"  end;\n  if CurStep=ssPostInstall then begin\n    if Lowercase(GetSHA256OfFile(ExpandConstant('{{app}}\\{EXE}')))<>'{digest}' then RaiseException('Controller hash mismatch');\n  end;\nend;\nprocedure InitializeUninstallProgressForm;")
    # Refuse to remove a shortcut repurposed by the user or a different app.
    text = sub(text, "procedure InitializeUninstallProgressForm;",
        f"""function InitializeUninstall(): Boolean;
var P, Target: String; Count: Integer;
begin
  Result := False;
  P := ExpandConstant('{{app}}');
  if Canon(P)<>Canon(ExpandConstant('{{localappdata}}\\Programs\\{app}')) then Exit;
  Count := 0;
  if not SafeTree(P,0,Count) then Exit;
  Target := AddBackslash(P)+'{EXE}';
  if not FileExists(Target) then Exit;
  if Lowercase(GetSHA256OfFile(Target))<>'{digest}' then Exit;
  if not SafeShortcut(ExpandConstant('{{userdesktop}}\\{app}.lnk'),Target,'--launch',True) then Exit;
  if not SafeShortcut(ExpandConstant('{{userprograms}}\\{app}\\Launch.lnk'),Target,'--launch',True) then Exit;
  if not SafeShortcut(ExpandConstant('{{userprograms}}\\{app}\\Update.lnk'),Target,'',True) then Exit;
  Result := True;
end;
procedure InitializeUninstallProgressForm;""")
    with Path(output).open("x", encoding="utf-8-sig") as f:
        f.write(text)
    return p

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("config","payload","output"):
        parser.add_argument("--"+key,type=Path,required=True)
    parser.add_argument("--wrapper-guid",required=True)
    parser.add_argument("--reviewed-sha256",required=True)
    a=parser.parse_args(argv)
    p=render(w.read_json(a.config),a.wrapper_guid,a.payload,a.reviewed_sha256,a.output)
    print(p["app_id"])

if __name__ == "__main__":
    main()
