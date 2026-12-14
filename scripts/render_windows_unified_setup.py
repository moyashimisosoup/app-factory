"""Render the single offline Setup entry point from two reviewed signed children.
No execution, download, signing or publication in this renderer.
"""
import argparse
from pathlib import Path
import re
import windows_dist as w
import windows_update_core as core


def render(profile, output, *, child_root, install_sha256, maintenance_sha256):
    w.validate_profile(profile)
    w.need(profile["update_adapter"] == "offline-fixture" and profile["rollback_policy"] == "compatible",
           "Compatible offline evaluation only.")
    for key in ("display_name", "publisher"):
        w.need(all(ch not in profile[key] for ch in "#;\\$%"), "Unsafe installer metadata.")
    root = core.path_root(child_root)
    core.plain(root, True)
    names = {"INSTALL": profile["app_id"] + "-Setup.exe",
             "MAINTENANCE": profile["app_id"] + "-Maintenance.exe"}
    fields = {"APP_ID": profile["app_id"], "APP_NAME": profile["display_name"],
              "PUBLISHER": profile["publisher"], "GUID": profile["installer_guid"],
              "VERSION": profile["version"]}
    for key, digest in (("INSTALL", install_sha256), ("MAINTENANCE", maintenance_sha256)):
        path = root / names[key]
        w.need(isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest),
               "Independent reviewed child digest required.")
        w.need(core.plain(path).st_size > 0 and core.digest_file(path) == digest, "Child hash mismatch.")
        fields[key + "_NAME"] = names[key]
        fields[key + "_DIGEST"] = digest
    template = (Path(__file__).resolve().parents[1] /
                "templates/windows-distribution/unified-setup.iss.tpl").read_text(encoding="utf-8")
    for key, value in fields.items():
        template = template.replace("@@" + key + "@@", value)
    w.need("@@" not in template, "Unresolved unified Setup placeholder.")
    with Path(output).open("x", encoding="utf-8-sig") as stream:
        stream.write(template)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--child-root", type=Path, required=True)
    parser.add_argument("--install-sha256", required=True)
    parser.add_argument("--maintenance-sha256", required=True)
    args = parser.parse_args()
    render(w.read_json(args.profile), args.output, child_root=args.child_root,
           install_sha256=args.install_sha256, maintenance_sha256=args.maintenance_sha256)
