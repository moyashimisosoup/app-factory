"""Generate a stable native launcher source for a reviewed worker bundle."""
import argparse
from pathlib import Path
import windows_dist as w
def render(p,output):
    w.validate_profile(p)
    source=(Path(__file__).resolve().parents[1]/"templates/windows-distribution/stable-launcher.cs.tpl").read_text(encoding="utf-8")
    text=source.replace("@@APP_ID@@",p["app_id"]).replace("@@VERSION@@",p["version"])
    w.need("@@" not in text,"Unresolved launcher placeholder.")
    with Path(output).open("x",encoding="utf-8") as out: out.write(text)
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("profile",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    render(w.read_json(args.profile),args.output)
