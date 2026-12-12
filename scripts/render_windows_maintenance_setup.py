"""Render a maintenance-only companion for a reviewed offline Setup bundle.
The existing signed offline builder owns signing and final receipt generation.
No network, installation directory writes or registration changes.
"""
import argparse
from pathlib import Path
import windows_dist as w
import build_windows_package as package
import windows_update_core as core
import windows_fixed_runtime as runtime


def render(profile, output, *, build_root, allowlist, bootstrap_sha256):
    w.validate_profile(profile)
    w.need(profile["update_adapter"] == "offline-fixture" and profile["rollback_policy"] == "compatible",
           "Compatible offline evaluation only.")
    for key in ("display_name", "publisher"):
        w.need(all(ch not in profile[key] for ch in "#;\\$%"), "Unsafe installer metadata.")
    root, entries = package.validate_inputs(profile, build_root, allowlist)
    archive_name = profile["app_id"] + "-update.zip"
    required = {"af-update-worker.exe", "app-dist.json", "initial/manifest.json",
                "initial/manifest.p7s", "initial/" + archive_name,
                "dependency-notice.txt", "AF-WINDOWS-MIT.txt", "AFLauncher.exe", runtime.RECEIPT}
    w.need(required.issubset({name for name, _, _ in entries}), "Maintenance bundle incomplete.")
    app = w.read_json(root / "app-dist.json")
    w.validate_profile(app)
    w.need({k: v for k, v in app.items() if k != "exe"} ==
           {k: v for k, v in profile.items() if k != "exe"}, "Installer profile mismatch.")
    w.need(runtime.read_receipt(root / runtime.RECEIPT, app) == runtime.receipt(root, app), "Invalid bundled runtime receipt.")
    manifest = core.manifest_from_trust(root / "initial/manifest.json", bootstrap_sha256)
    w.inspect_package(app, manifest, root / "initial" / archive_name, "0.0.0")
    template = (Path(__file__).resolve().parents[1] /
                "templates/windows-distribution/maintenance.iss.tpl").read_text(encoding="utf-8")
    fields = {"APP_ID": app["app_id"], "GUID": app["installer_guid"],
              "APP_NAME": app["display_name"], "PUBLISHER": app["publisher"],
              "VERSION": app["version"], "DIGEST": bootstrap_sha256,
              "ARCHIVE": archive_name, "RUNTIME_DIGEST": core.digest_file(root / runtime.RECEIPT)}
    for key, value in fields.items():
        template = template.replace("@@" + key + "@@", value)
    w.need("@@" not in template, "Unresolved maintenance placeholder.")
    with Path(output).open("x", encoding="utf-8-sig") as stream:
        stream.write(template)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--build-root", type=Path, required=True)
    parser.add_argument("--allowlist", type=Path, required=True)
    parser.add_argument("--bootstrap-sha256", required=True)
    args = parser.parse_args()
    render(w.read_json(args.profile), args.output, build_root=args.build_root,
           allowlist=w.read_json(args.allowlist), bootstrap_sha256=args.bootstrap_sha256)
