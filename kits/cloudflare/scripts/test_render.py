import copy
import tempfile
import unittest
from pathlib import Path
from render import read,validate,render
PROFILE=Path(__file__).resolve().parents[1]/"profile.example.json"
class RenderTests(unittest.TestCase):
    def test_select(self):
        p=read(PROFILE)
        with tempfile.TemporaryDirectory() as t:
            o=Path(t)/"generated"
            render(p,o)
            self.assertTrue((o/"modules/sync-reference.md").is_file())
            self.assertFalse((o/"modules/storage.md").exists())
            with self.assertRaises(ValueError):
                render(p,o)
    def test_fail_closed(self):
        p=read(PROFILE)
        for mutation in (
            lambda q:q.update(remote_deploy=True),
            lambda q:q.update(plan="paid"),
            lambda q:q.update(modules=["Core","Sync"]),
            lambda q:q["environments"]["production"].update(d1_id=q["environments"]["staging"]["d1_id"]),
            lambda q:q["environments"]["staging"].update(account_id="real-account"),
            lambda q:q.update(slug="../bad"),
        ):
            q=copy.deepcopy(p); mutation(q)
            with self.assertRaises(ValueError): validate(q)
    def test_core_only(self):
        p=read(PROFILE)
        p["modules"]=["Core"]
        for e in p["environments"].values(): e["d1_id"]=None
        with tempfile.TemporaryDirectory() as t:
            o=Path(t)/"core"
            render(p,o)
            self.assertFalse((o/"migrations").exists())
if __name__=="__main__": unittest.main()
