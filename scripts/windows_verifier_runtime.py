"""Call the built-in Windows PowerShell verifier, without PATH or trust overrides.

Only the two shipped gate scripts are callable. A missing/blocked system runtime
is an error, not a reason to weaken signing policy. Hosted fixture only until
real positive provider and clean-machine acceptance complete.
"""
from __future__ import annotations
import os
from pathlib import Path
import subprocess
import sys
import windows_dist as w

GATES = {"verify_windows_manifest.ps1", "verify_windows_signatures.ps1"}

def system_powershell():
    w.need(os.name == "nt", "Windows verifier required.")
    import ctypes
    buf = ctypes.create_unicode_buffer(32768)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    length = kernel.GetSystemDirectoryW(buf, len(buf))
    w.need(0 < length < len(buf), "Windows system directory unavailable.")
    exe = Path(buf.value) / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    w.need(exe.is_file(), "Built-in Windows PowerShell is unavailable.")
    return exe

def run_gate(name, args, *, timeout):
    w.need(name in GATES, "Unknown verifier gate.")
    shell = system_powershell()
    gate = Path(__file__).resolve().with_name(name)
    w.need(gate.is_file(), "Bundled signature verifier missing.")
    if getattr(sys, "frozen", False):
        import ctypes
        if not ctypes.windll.kernel32.SetDllDirectoryW(None):
            raise OSError("Cannot reset frozen DLL search path.")
    # A parent pwsh process can export PSModulePath for PowerShell 7.
    # Keep only the built-in Desktop modules for this child, never user modules.
    env = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}
    env["PSModulePath"] = str(shell.parent / "Modules")
    return subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-File",
                           str(gate), *[str(arg) for arg in args]],
                          capture_output=True, timeout=timeout, check=False,
                          creationflags=subprocess.CREATE_NO_WINDOW, env=env)
