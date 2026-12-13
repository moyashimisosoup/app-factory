"""Owned fixed-runtime restoration for reviewed local offline Setup only.

The outer Setup is independently trusted; the installed receipt is ownership
metadata, not a signature or trust root. Same-user hostile modification is out
of scope, as in the update core. No deletion or new registry entries.
"""
import hashlib
import json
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
        replace_verified_file(source / name, dst, desired["files"][name])
        count += 1
    w.need(receipt(install, p) == desired, "Fixed runtime verification failed.")
    # Commit ownership last. Old ownership allows retry if replacement stopped
    # halfway. This is not a whole-directory or power-loss transaction.
    core.atomic_json(install / RECEIPT, desired)
    return count


def replace_verified_file(source, destination, digest):
    fd, temp = tempfile.mkstemp(prefix=".af-runtime-", dir=destination.parent)
    os.close(fd)
    try:
        shutil.copyfile(source, temp)
        w.need(core.digest_file(Path(temp)) == digest, "Runtime copy changed.")
        os.replace(temp, destination)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def uninstall_ownership(install, p):
    """Bind Inno's original hashes and file names to the registered install."""
    import winreg
    install = core.path_root(install)
    core.plain(install, True)
    read_receipt(install / RECEIPT, p)
    def string(key, name):
        value, kind = winreg.QueryValueEx(key, name)
        w.need(kind == winreg.REG_SZ and isinstance(value,str), "Invalid uninstall receipt.")
        return value
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                         "Software\\AppFactoryApps\\" + p["app_id"]) as key:
        exe = Path(string(key,"AFUninstallPath")).absolute()
        expected = {".exe": string(key,"AFUninstallExeSha256"),
                    ".dat": string(key,"AFUninstallDataSha256"),
                    ".msg": string(key,"AFUninstallMsgSha256")}
    w.need(exe.parent == install and re.fullmatch(r"unins[0-9]{3}\.exe",exe.name,re.IGNORECASE),
           "Unexpected uninstaller path.")
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                         "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{" +
                         p["installer_guid"] + "}_is1",0,winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
        command=string(key,"UninstallString")
        w.need(command in (str(exe), '"'+str(exe)+'"'), "Registered uninstall command mismatch.")
    w.need(all(re.fullmatch("[0-9a-f]{64}", digest) or (suffix == ".msg" and digest == "")
               for suffix, digest in expected.items()), "Invalid uninstall ownership digest.")
    files = {exe.with_suffix(suffix).name: digest for suffix, digest in expected.items()}
    return exe, files


def check_uninstall_tree(install):
    # The original deletion log only applies to the real install directory.
    def fail(error):
        raise error
    for current,dirs,names in os.walk(install,followlinks=False,onerror=fail):
        current=Path(current);core.plain(current,True)
        for name in dirs: core.plain(current/name,True)
        for name in names: core.plain(current/name)


def check_uninstall_files(folder, files):
    for name, digest in files.items():
        path = folder / name
        if not digest:
            w.need(not path.exists() and not path.is_symlink(),"Unexpected uninstall message file.")
        else:
            w.need(core.digest_file(path) == digest,
                   "Uninstaller or deletion log changed.")


def verified_uninstaller(install, p):
    """Verify the captured executable and deletion log before running either."""
    exe, files = uninstall_ownership(install, p)
    check_uninstall_tree(install)
    check_uninstall_files(install, files)
    return exe


def check_uninstall_backup(backup, files):
    core.plain(backup, True)
    w.need({path.name for path in backup.iterdir()} == {name for name, digest in files.items() if digest},
           "Unexpected uninstall backup contents.")
    check_uninstall_files(backup, files)


def maintain_uninstaller(root, install, p, *, restore_backup=False):
    """Capture or restore exact registered bytes while the caller holds the core lock."""
    _, files = uninstall_ownership(install, p)
    check_uninstall_tree(install)
    fingerprint = hashlib.sha256(json.dumps(files, sort_keys=True).encode("utf-8")).hexdigest()
    staging = root / "staging"
    backup = staging / ("uninstall-backup-" + fingerprint)
    if restore_backup:
        check_uninstall_backup(backup, files)
        # An unexpected message file is never owned by this registration.
        for name, digest in files.items():
            if not digest:
                check_uninstall_files(install, {name: digest})
        restored = 0
        for name, digest in files.items():
            target = install / name
            if digest and (not target.exists() or core.digest_file(target) != digest):
                replace_verified_file(backup / name, target, digest)
                restored += 1
        check_uninstall_files(install, files)
        return {"status": "uninstaller_verified", "restored_files": restored}

    check_uninstall_files(install, files)
    if backup.exists() or backup.is_symlink():
        check_uninstall_backup(backup, files)
        return {"status": "uninstaller_backed_up", "created": False}
    with tempfile.TemporaryDirectory(prefix="uninstall-capture-", dir=staging) as work:
        snapshot = Path(work) / "backup"
        snapshot.mkdir()
        for name, digest in files.items():
            if digest:
                shutil.copyfile(install / name, snapshot / name)
        check_uninstall_backup(snapshot, files)
        snapshot.rename(backup)
    return {"status": "uninstaller_backed_up", "created": True}
