"""Owned fixed-runtime restoration for reviewed local offline Setup only.

The outer Setup is independently trusted; the installed receipt is ownership
metadata, not a signature or trust root. Same-user hostile modification is out
of scope, as in the update core. No deletion or new registry entries.
"""
import os
import re
import shutil
import tempfile
from pathlib import Path
import windows_dist as w
import windows_update_core as core

RECEIPT = "af-runtime-receipt.json"
FILES = ("AFLauncher.exe", "af-update-worker.exe", "app-dist.json",
         "dependency-notice.txt", "AF-WINDOWS-MIT.txt")


def receipt(folder, p):
    return {"schema_version": 1, "identity": core.identity(p), "version": p["version"],
            "files": {name: core.digest_file(folder / name) for name in FILES}}


def read_receipt(path, p):
    core.plain(path)
    value = w.read_json(path)
    w.strict(value, {"schema_version", "identity", "version", "files"})
    w.need(value["identity"] == core.identity(p), "Runtime ownership mismatch.")
    w.version(value["version"])
    w.need(type(value["files"]) is dict and set(value["files"]) == set(FILES) and
           all(isinstance(d, str) and re.fullmatch("[0-9a-f]{64}", d) for d in value["files"].values()),
           "Invalid runtime ownership record.")
    return value


def registered_install(p, root, install):
    """Bind a CLI invocation to the same per-user registered default install."""
    w.need(os.name == "nt", "Windows registration required.")
    import winreg
    local = Path(os.environ["LOCALAPPDATA"]).absolute()
    install = core.path_root(install)
    w.need(install == local / "Programs" / p["app_id"] and
           Path(root).absolute() == local / p["app_id"] / "managed",
           "Non-default installation is not supported.")
    core.plain(install, True)
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                       "Software\\AppFactoryApps\\" + p["app_id"]) as key:
        recorded, kind = winreg.QueryValueEx(key, "InstallDir")
        w.need(kind == winreg.REG_SZ and Path(recorded).absolute() == install,
               "Installation registration mismatch.")
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                        "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{" +
                        p["installer_guid"] + "}_is1", 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY):
        pass
    return install


def preflight(install, source, p, digest):
    install = core.path_root(install)
    source = core.path_root(source)
    core.plain(install, True)
    core.plain(source, True)
    w.need(install != source, "Independent source required.")
    w.need(isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest) and
           core.digest_file(source / RECEIPT) == digest, "Runtime receipt trust mismatch.")
    desired = read_receipt(source / RECEIPT, p)
    w.need(desired == receipt(source, p), "Bundled runtime bytes mismatch.")
    existing = read_receipt(install / RECEIPT, p)
    w.need(w.version(existing["version"]) <= w.version(desired["version"]),
           "Runtime downgrade refused.")
    if existing["version"] == desired["version"]:
        w.need(existing == desired, "Same-version runtime differs from original bundle.")
    # Only receipt-owned paths are touched; reject a reparse or directory at any
    # owned name, including a dangling link. Unrelated paths remain untouched.
    for name in FILES:
        dst = install / name
        if dst.exists() or dst.is_symlink():
            core.plain(dst)
    return existing, desired


def restore(install, source, p, digest):
    existing, desired = preflight(install, source, p, digest)
    count = 0
    for name in FILES:
        dst = install / name
        if dst.exists() and core.digest_file(dst) == desired["files"][name]:
            continue
        fd, temp = tempfile.mkstemp(prefix=".af-runtime-", dir=install)
        os.close(fd)
        try:
            shutil.copyfile(source / name, temp)
            w.need(core.digest_file(Path(temp)) == desired["files"][name], "Runtime copy changed.")
            os.replace(temp, dst)
            count += 1
        finally:
            if os.path.exists(temp):
                os.unlink(temp)
    w.need(receipt(install, p) == desired, "Fixed runtime verification failed.")
    # Commit ownership last. Old ownership allows retry if replacement stopped
    # halfway. This is not a whole-directory or power-loss transaction.
    core.atomic_json(install / RECEIPT, desired)
    return count
