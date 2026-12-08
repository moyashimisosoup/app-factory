"""Generate fictional legacy-format archives and CI metadata, offline only."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile
import windows_legacy_audit as audit

def main(root):
    root=Path(root);root.mkdir()
    result={}
    for app,c in audit.CONTRACTS.items():
        dest=root/app;dest.mkdir()
        archive=dest/c["asset"]
        with zipfile.ZipFile(archive,"x") as z:
            for name in c["required"]:z.writestr(name,b"fictional fixture")
            if app=="pdf-works":z.writestr("_internal/Qt6Core.dll",b"fictional runtime")
        raw=archive.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        sums=dest/"SHA256SUMS.txt";sums.write_text(digest+"  "+archive.name+"\n",encoding="ascii")
        result[app]={"archive":str(archive),"checksum":str(sums),"sha":digest,"size":len(raw)}
    print(json.dumps(result,separators=(",",":")))
if __name__=="__main__":main(sys.argv[1])
