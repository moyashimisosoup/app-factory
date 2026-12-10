"""Fixed-policy GUI entrypoint; no arguments needed for ordinary evaluation use."""
from __future__ import annotations
import argparse
import ctypes
import os
from pathlib import Path
import uuid
import tkinter as tk
from tkinter import messagebox

import render_windows_fixed_setup as fixed
import windows_dist as w
import windows_online_setup_ui as ui
import windows_online_install as install
import windows_verifier_runtime as verifier


def local_appdata():
    w.need(os.name == "nt", "Windows required.")
    # FOLDERID_LocalAppData; no environment-derived destination.
    guid = (ctypes.c_ubyte * 16).from_buffer_copy(
        uuid.UUID("F1B32785-6FBA-4FCF-9D55-7B8E7F157091").bytes_le)
    result = ctypes.c_void_p()
    shell = ctypes.WinDLL("shell32", use_last_error=True)
    ole = ctypes.WinDLL("ole32", use_last_error=True)
    shell.SHGetKnownFolderPath.argtypes = [
        ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_void_p)]
    shell.SHGetKnownFolderPath.restype = ctypes.c_long
    ole.CoTaskMemFree.argtypes = [ctypes.c_void_p]
    ole.CoTaskMemFree.restype = None
    hr = shell.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(result))
    try:
        w.need(hr == 0 and result.value, "LocalAppData folder unavailable.")
        return Path(ctypes.wstring_at(result.value))
    finally:
        if result.value:
            ole.CoTaskMemFree(result)


# Reserved only by the new AF evaluation app contract. The cooperating
# foreground app returns this after saving and closing all of its files.
UPDATE_REQUEST_EXIT = 0xAF51

def launch_or_request_update(profile, pin, managed):
    # install.launch keeps the lock for the actual foreground process lifetime.
    # The context has exited before this result is acted upon.
    result = install.launch(profile, pin, managed, confirm_launch=True)
    return None if result == UPDATE_REQUEST_EXIT else result

def main(config, argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    modes = p.add_mutually_exclusive_group()
    modes.add_argument("--smoke", action="store_true")
    modes.add_argument("--launch", action="store_true")
    a = p.parse_args(argv)
    fixed.validate(config)
    profile, policy, pin = (config[k] for k in
                            ("profile", "feed_policy", "pe_signer_sha256"))
    for name in verifier.GATES:
        w.need(Path(verifier.__file__).resolve().with_name(name).is_file(),
               "Bundled signature gate missing.")
    verifier.system_powershell()
    local = local_appdata()
    base, managed, downloads = fixed.roots(config, local)
    if a.smoke:
        # No filesystem writes, network or app execution.
        root = tk.Tk()
        ui.Setup(root, profile, policy, pin, managed, downloads)
        root.update_idletasks()
        root.destroy()
        return 0
    if a.launch:
        try:
            managed, _ = fixed.check_owned(config, local)
            result = launch_or_request_update(profile, pin, managed)
            if result is not None:
                return result
            # An explicit in-app request opens the GUI; it does not grant
            # network or install consent. The user still confirms in Setup.
        except Exception:
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror("起動できません", "インストール状況と電子署名を確認してください。")
            root.destroy()
            return 2
    root = tk.Tk()
    def prepare():
        fixed.check_owned(config, local, create=True)
    ui.Setup(root, profile, policy, pin, managed, downloads, prepare_local=prepare)
    root.mainloop()
    return 0
