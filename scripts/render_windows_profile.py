"""Generate a new app's distribution planning files without changing its source.
No tool install, credentials, release, network, GitHub mutation or runtime deployment.
"""
import argparse
import json
from pathlib import Path
import windows_dist as w

def render(p,output):
    w.validate_profile(p)
    output=Path(output)
    output.mkdir() # require a new directory; no overwrites
    (output/"app-dist.json").write_text(json.dumps(p,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    (output/"distribution-plan.json").write_text(json.dumps(w.plan(p),ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    (output/"DISTRIBUTION.md").write_text(
        "# Windows distribution onboarding\n\n"
        "Profile: "+p["app_id"]+" / "+p["kit_version"]+"\n\n"
        "This is a planning skeleton, NOT a production installer or updater.\n"
        "Review the pinned App Factory Windows Kit source and its license before reuse.\n"
        "Keep existing application paths, update formats and GUIDs unchanged until reviewed.\n"
        "Use separate app data, version and install roots. Keep real data out of CI.\n"
        "Record the kit commit SHA and the app's build, smoke, migration and update adapters.\n\n"
        "- [ ] Profile / stable identifiers / existing install and data compatibility\n"
        "- [ ] Installer tool terms / source rights / build adapter\n"
        "- [ ] Japanese per-user setup, path checks, shortcuts and optional startup\n"
        "- [ ] Real installed-app A to B update and verified rollback/data compatibility\n"
        "- [ ] Uninstall and reinstall data preservation\n"
        "- [ ] Windows CI, ordinary-user and physical device acceptance\n"
        "- [ ] Private/public distribution source and signing policy\n"
        "- [ ] Owner approval and release artifact verification\n",encoding="utf-8")
    return output

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    render(w.read_json(args.profile),args.output)
