"""Render and validate an app-specific evaluation Setup entrypoint.

The approved policy is compiled into Python source, not read from a mutable
adjacent JSON file at runtime. This is still an evaluation-only distribution
profile. No signing, trust enrollment, or publication is performed here.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path

import windows_dist as w
import windows_signed_feed as signed
import windows_online_install as install
import windows_update_core as core

KEYS = {"schema_version", "profile", "feed_policy", "pe_signer_sha256"}
MARKER = ".af-fixed-setup-v1"


def validate(config):
    w.strict(config, KEYS)
    signed.validate_policy(config["profile"], config["feed_policy"])
    install.validate_pin(config["pe_signer_sha256"])
    w.need(config["profile"]["rollback_policy"] == "compatible",
           "Migration adapter required.")
    return config


def fingerprint(config):
    validate(config)
    raw = json.dumps(config, sort_keys=True, ensure_ascii=True,
                     separators=(",", ":")).encode("ascii")
    return hashlib.sha256(raw).hexdigest()


def render(config, output):
    validate(config)
    data = json.dumps(config, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"))
    # repr embeds the JSON as a Python string literal, never executable input.
    source = (
        "# Generated evaluation entrypoint. Do not edit after approval.\n"
        "import json\n"
        "from windows_fixed_setup import main\n"
        "CONFIG = json.loads(" + repr(data) + ")\n"
        "if __name__ == '__main__':\n"
        "    raise SystemExit(main(CONFIG))\n"
    )
    with Path(output).open("x", encoding="utf-8") as stream:
        stream.write(source)
    return fingerprint(config)


def roots(config, local_appdata):
    validate(config)
    # Dedicated namespace; never silently migrate an existing AF offline or
    # production app. The caller gets local_appdata from the Windows shell API.
    local = Path(local_appdata).absolute()
    core.plain(core.path_root(local), True)
    base = local / "AppFactoryEvaluation" / config["profile"]["app_id"]
    return base, base / "managed", base / "downloads"


def check_owned(config, local_appdata, *, create=False):
    base, managed, downloads = roots(config, local_appdata)
    namespace = base.parent
    if not namespace.exists() and not namespace.is_symlink():
        w.need(create, "Evaluation setup is not initialized.")
        namespace.mkdir()
    core.plain(namespace, True)
    if not base.exists() and not base.is_symlink():
        w.need(create, "Evaluation setup is not initialized.")
        base.mkdir()
        with (base / MARKER).open("xb") as stream:
            stream.write((fingerprint(config) + "\n").encode("ascii"))
    core.plain(base, True)
    core.plain(base / MARKER)
    with (base / MARKER).open("rb") as stream:
        owner = stream.read(66)
    w.need(owner == (fingerprint(config) + "\n").encode("ascii"),
           "Fixed Setup policy or identity changed; explicit migration required.")
    if not downloads.exists() and not downloads.is_symlink():
        w.need(create, "Download root is missing.")
        downloads.mkdir()
    core.plain(downloads, True)
    if managed.exists() or managed.is_symlink():
        core.validated_root(managed, config["profile"])
    return managed, downloads


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args(argv)
    print(render(w.read_json(a.config), a.output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
