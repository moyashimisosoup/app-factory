"""Render a synthetic Inno Setup adapter, never invoke a compiler here.
Evaluation-only: validated profile + one synthetic executable. No production deployment.
"""
import argparse
from pathlib import Path
import windows_dist as w

def render(profile, output):
    w.validate_profile(profile)
    w.need(profile["update_adapter"]=="offline-fixture","Fixture only.")
    output=Path(output)
    # Inno preprocessor literals must never contain directives, quotes or path separators.
    for k in ("display_name","publisher"):
        w.need(all(ch not in profile[k] for ch in "#;\\$%") ,"Unsafe installer metadata.")
    fields={"APP_ID":profile["app_id"],"GUID":profile["installer_guid"],"APP_NAME":profile["display_name"],"PUBLISHER":profile["publisher"],"EXE":profile["exe"],"VERSION":profile["version"],"DESKTOP_FLAGS":"" if profile["desktop_default"] else "Flags: unchecked"}
    template=(Path(__file__).resolve().parents[1]/"templates/windows-distribution/fixture.iss.tpl").read_text(encoding="utf-8")
    for k,v in fields.items(): template=template.replace("@@"+k+"@@",v)
    w.need("@@" not in template,"Unresolved placeholder.")
    with output.open("x",encoding="utf-8-sig") as out: out.write(template)
    return output

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("profile",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    render(w.read_json(args.profile),args.output)
