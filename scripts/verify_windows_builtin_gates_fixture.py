"""Hosted Windows negative fixture using the real built-in verifier runtime."""
import json
import os
from pathlib import Path
import tempfile
import windows_verifier_runtime as runtime

def main():
    root = Path(os.environ["RUNNER_TEMP"]) / "af-windows-fixture" / "payload"
    assert (root/"Sample.exe").is_file()
    with tempfile.TemporaryDirectory() as d:
        allow = Path(d)/"allowlist.json"
        def reject(data, message):
            allow.write_text(json.dumps(data), encoding="utf-8")
            result = runtime.run_gate("verify_windows_signatures.ps1",
                                      ["-Root", root, "-Allowlist", allow,
                                       "-ExpectedSignerSha256", "0"*64], timeout=60)
            assert result.returncode != 0 and message.encode() in result.stderr, (result.returncode, result.stderr)
        reject(["Sample.exe"], "Missing valid timestamped Authenticode signature")
        reject("Sample.exe", "Invalid signing allowlist")
        reject([["Sample.exe"]], "Unsafe signing path")
    print("Built-in Windows PowerShell: unsigned PE and malformed allowlist rejected")

if __name__ == "__main__":
    main()
