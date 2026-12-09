"""Generate disposable synthetic icon/profile inputs for the hosted CI fixture."""
import json
from pathlib import Path
import sys
import uuid
import test_windows_icon_pack as t

def main():
    folder, icon, profile = map(Path, sys.argv[1:])
    for n in t.ico.SIZES:
        (folder / f"icon-{n}.png").write_bytes(t.png(n))
    t.ico.write(folder, icon)
    p = json.loads(Path("templates/windows-distribution/app-dist.example.json").read_text(encoding="utf-8"))
    p.update(app_id="af-build-pipeline-fixture", installer_guid=str(uuid.uuid4()))
    profile.write_text(json.dumps(p), encoding="utf-8")

if __name__ == "__main__":
    main()
