#!/usr/bin/env python3
"""Offline Windows distribution kit prototype: validate settings and inspect ZIPs.
No download, installation, extraction, signing, execution or repository writes.
Hashes are integrity checks, not authentication. Only unsigned-preview fixtures.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import stat
import sys
import uuid
import zipfile
from pathlib import Path

KIT_VERSION = "0.1.0-prototype"
MAX_ZIP = 512 * 1024 * 1024
MAX_UNPACKED = 1024 * 1024 * 1024
MAX_FILES = 10000
PROFILE_KEYS = {
    "schema_version", "kit_version", "app_id", "display_name", "publisher",
    "installer_guid", "exe", "architecture", "version", "channel",
    "desktop_default", "startup_default", "update_adapter", "distribution_source",
    "signing_policy", "data_schema", "rollback_policy",
}
MANIFEST_KEYS = {"schema_version", "app_id", "architecture", "channel",
                 "version", "filename", "size", "sha256"}
SLUG = re.compile(r"[a-z][a-z0-9-]{2,48}[a-z0-9]")
VERSION = re.compile(r"(0|[1-9][0-9]{0,4})\.(0|[1-9][0-9]{0,4})\.(0|[1-9][0-9]{0,4})")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._()-]{0,119}")
RESERVED = {"CON", "PRN", "AUX", "NUL", "CLOCK$"} | {
    f"{p}{n}" for p in ("COM", "LPT") for n in range(1, 10)
}

class ValidationError(ValueError):
    pass

def need(ok, message):
    if not ok:
        raise ValidationError(message)

def pairs(items):
    d = {}
    for k, v in items:
        need(k not in d, "Duplicate JSON key.")
        d[k] = v
    return d

def read_json(path):
    with Path(path).open("rb") as f:
        raw = f.read(65537)
    need(len(raw) <= 65536, "JSON too large.")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs)

def strict(d, fields):
    need(type(d) is dict and set(d) == fields, "Missing or unknown fields.")
    need(type(d["schema_version"]) is int and d["schema_version"] == 1, "Unsupported schema.")

def safe_component(s):
    need(isinstance(s, str) and NAME.fullmatch(s) is not None, "Unsafe Windows filename.")
    need(not s.endswith((" ", ".")) and s.split(".")[0].rstrip(" ").upper() not in RESERVED, "Reserved Windows filename.")
    return s

def version(s):
    need(isinstance(s, str) and VERSION.fullmatch(s) is not None, "Version must be numeric major.minor.patch.")
    parts = tuple(map(int, s.split(".")))
    need(all(n <= 65535 for n in parts), "Version exceeds PE numeric limit.")
    return parts

def validate_profile(p):
    strict(p, PROFILE_KEYS)
    need(p["kit_version"] == KIT_VERSION, "Kit version mismatch.")
    need(isinstance(p["app_id"], str) and SLUG.fullmatch(p["app_id"]) is not None, "Invalid app ID.")
    safe_component(p["app_id"])
    for k in ("display_name", "publisher"):
        s = p[k]
        need(isinstance(s, str) and 1 <= len(s.strip()) <= 80 and s == s.strip()
             and all(c.isprintable() and c not in '"{}<>\u2028\u2029' for c in s), "Invalid display metadata.")
    g = p["installer_guid"]
    need(isinstance(g, str), "Invalid installer GUID.")
    try:
        parsed = uuid.UUID(g)
    except ValueError:
        raise ValidationError("Invalid installer GUID.") from None
    need(str(parsed) == g and parsed.version == 4, "Use a canonical, unique UUIDv4.")
    need(safe_component(p["exe"]).lower().endswith(".exe"), "Entry must be EXE.")
    need(p["architecture"] == "x64", "Prototype supports x64 only.")
    version(p["version"])
    need(p["channel"] == "preview", "Only preview channel supported.")
    need(type(p["desktop_default"]) is bool and type(p["startup_default"]) is bool, "Shortcut defaults must be boolean.")
    need(p["startup_default"] is False, "Startup must default off.")
    need(p["update_adapter"] in ("existing", "offline-fixture"), "Unknown update adapter.")
    need(p["distribution_source"] == "offline", "Prototype has no network source.")
    need(p["signing_policy"] == "unsigned-preview", "Signed channel not implemented; refuse.")
    need(type(p["data_schema"]) is int and 1 <= p["data_schema"] <= 65535, "Invalid data schema.")
    need(p["rollback_policy"] in ("compatible", "backup-required"), "Rollback policy required.")
    return p

def plan(p):
    validate_profile(p)
    app = p["app_id"]
    return {
        "kit_version": KIT_VERSION,
        "app_id": app,
        "paths": {
            "install_default": "%LOCALAPPDATA%\\Programs\\" + app,
            "data": "%LOCALAPPDATA%\\" + app + "\\data",
            "managed_versions": "%LOCALAPPDATA%\\" + app + "\\managed\\versions",
        },
        "managed_root": "%LOCALAPPDATA%\\\\" + app + "\\\\managed",
        "stable_registry_key": "HKCU\\Software\\AppFactoryApps\\" + app,
        "mutex": "Local\\AppFactoryApps." + app,
        "release_label": p["version"] + "-preview",
        "pe_version": p["version"] + ".0",
        "assets": [app + "-Setup.exe", app + "-update.zip", "manifest.json"],
        "required_gates": [
            "installer-tool-license", "real-installer", "non-admin-install",
            "installed-smoke", "actual-A-to-B-update", "old-version-and-data-preservation",
            "failed-update-and-rollback", "uninstall-canaries", "physical-user-acceptance",
            "signing-and-release-approval",
        ],
        "status": "prototype-only",
    }

def sha256_stream(f):
    h = hashlib.sha256()
    total = 0
    for chunk in iter(lambda: f.read(1024 * 1024), b""):
        total += len(chunk)
        need(total <= MAX_ZIP, "ZIP too large.")
        h.update(chunk)
    return total, h.hexdigest()

def inspect_zip(z, exe):
    seen = {}
    spellings = {}
    files = set()
    total = 0
    entries = z.infolist()
    need(0 < len(entries) <= MAX_FILES, "Invalid ZIP entry count.")
    for info in entries:
        raw = info.orig_filename
        need(raw == info.filename and "\\" not in raw, "Unsafe archive name.")
        directory = info.is_dir()
        name = raw[:-1] if directory else raw
        parts = name.split("/")
        need(0 < len(parts) <= 24 and len(name) <= 240, "Archive path too long.")
        for part in parts:
            safe_component(part)
        for i in range(1,len(parts)+1):
            prefix="/".join(parts[:i])
            previous=spellings.setdefault(prefix.casefold(),prefix)
            need(previous==prefix,"Ambiguous case-colliding archive directory.")
        key = name.casefold()
        need(key not in seen, "Duplicate/case-colliding archive path.")
        seen[key] = directory
        mode = (info.external_attr >> 16) & 0xffff
        kind = stat.S_IFMT(mode)
        need(kind in (0, stat.S_IFREG, stat.S_IFDIR), "Archive special file or link.")
        need(not (info.external_attr & 0x400), "Archive reparse attribute.")
        need(kind == 0 or (kind == stat.S_IFDIR) == directory, "Archive type mismatch.")
        need(not (info.flag_bits & 1), "Encrypted ZIP not supported.")
        need(info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), "Unsupported compression.")
        need(not directory or info.file_size == 0, "Directory entry contains bytes.")
        total += info.file_size
        need(total <= MAX_UNPACKED, "Expanded ZIP too large.")
        if not directory:
            files.add(key)
    for key in seen:
        parts = key.split("/")
        for i in range(1, len(parts)):
            need("/".join(parts[:i]) not in files, "File/directory collision.")
    # Require exact root executable spelling. No payload is extracted or run.
    need(exe in z.namelist() and exe.casefold() in files, "Expected root EXE missing.")
    need(z.getinfo(exe).file_size > 0, "Empty entry EXE.")
    need(z.testzip() is None, "Archive CRC mismatch.")
    return {"files": len(files), "uncompressed_bytes": total}

def inspect_package(p, m, archive, current_version):
    validate_profile(p)
    strict(m, MANIFEST_KEYS)
    for k in ("app_id", "architecture", "channel", "version"):
        need(m[k] == p[k], "Manifest/profile mismatch.")
    need(version(m["version"]) > version(current_version), "Update is not newer.")
    need(safe_component(m["filename"]) == Path(archive).name and m["filename"].endswith(".zip"), "Archive filename mismatch.")
    need(type(m["size"]) is int and 0 < m["size"] <= MAX_ZIP, "Invalid archive size.")
    need(isinstance(m["sha256"], str) and re.fullmatch("[0-9a-f]{64}", m["sha256"]) is not None, "Invalid SHA256.")
    # Same open handle for hash and ZIP read. Caller must not reuse results to trust a changed file.
    with Path(archive).open("rb") as f:
        size, digest = sha256_stream(f)
        need(size == m["size"] and digest == m["sha256"], "Archive size/hash mismatch.")
        f.seek(0)
        with zipfile.ZipFile(f) as z:
            report = inspect_zip(z, p["exe"])
    return {"status": "integrity-only", "authenticity_verified": False,
            "installation_authorized": False, **report}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("plan")
    p.add_argument("profile", type=Path)
    q = sub.add_parser("inspect")
    q.add_argument("profile", type=Path)
    q.add_argument("manifest", type=Path)
    q.add_argument("archive", type=Path)
    q.add_argument("--current-version", required=True)
    args = parser.parse_args()
    try:
        profile = read_json(args.profile)
        result = plan(profile) if args.command == "plan" else inspect_package(
            profile, read_json(args.manifest), args.archive, args.current_version)
    except (ValueError, OSError, zipfile.BadZipFile, NotImplementedError, RuntimeError, TypeError):
        print("Windows Distribution Kit: validation failed. Check local input; nothing was installed.", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return 0

if __name__ == "__main__":
    sys.exit(main())
