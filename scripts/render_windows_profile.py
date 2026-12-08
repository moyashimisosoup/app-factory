"""Generate a new app's distribution planning files without changing its source.
No tool install, credentials, release, network, GitHub mutation or runtime deployment.
"""
import argparse
import json
from pathlib import Path
import windows_dist as w
import windows_adoption_evidence as evidence

def render(p,output,*,kit_commit=None,app_commit=None):
    w.validate_profile(p)
    if (kit_commit is None) != (app_commit is None):
        raise ValueError("Both immutable commits are required together.")
    record = None
    if kit_commit is not None:
        record = evidence.new_record(p["app_id"], kit_commit, app_commit,
                                     w.plan(p)["release_label"], p["signing_policy"])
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
    if record is not None:
        with (output/"acceptance.json").open("x",encoding="utf-8") as stream:
            json.dump(record,stream,ensure_ascii=False,indent=2)
            stream.write("\n")
    return output

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--kit-commit")
    parser.add_argument("--app-commit")
    args=parser.parse_args()
    try:
        render(w.read_json(args.profile),args.output,kit_commit=args.kit_commit,app_commit=args.app_commit)
    except (OSError, ValueError, TypeError):
        parser.exit(2,"Invalid profile, commits or output directory. Check local inputs.\n")
