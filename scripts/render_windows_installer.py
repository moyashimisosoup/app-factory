"""Render a synthetic Inno Setup adapter, never invoke a compiler here.
Evaluation-only: validated profile + explicit synthetic build file allowlist. No production deployment.
"""
import argparse
from pathlib import Path
import windows_dist as w
import build_windows_package as package

def render(profile, output, *, build_root=None, allowlist=None):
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
    template=(Path(__file__).resolve().parents[1]/"templates/windows-distribution/fixture.iss.tpl").read_text(encoding="utf-8")
    for k,v in fields.items(): template=template.replace("@@"+k+"@@",v)
    w.need("@@" not in template,"Unresolved placeholder.")
    with output.open("x",encoding="utf-8-sig") as out: out.write(template)
    return output

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("profile",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--build-root",type=Path)
    p.add_argument("--allowlist",type=Path)
    args=p.parse_args()
    render(w.read_json(args.profile),args.output,build_root=args.build_root,allowlist=w.read_json(args.allowlist) if args.allowlist else None)
