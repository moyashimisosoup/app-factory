import copy
import itertools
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
    def test_module_selection_matrix(self):
        optional=["Auth","Database","Sync","Storage","Scheduler","Monitor"]
        expected={
            "Auth":"modules/auth-reference.md",
            "Database":"migrations/0001_initial.sql",
            "Sync":"modules/sync-reference.md",
            "Storage":"modules/storage.md",
            "Scheduler":"modules/scheduler.md",
            "Monitor":"modules/monitor.mjs",
        }
        accepted=rejected=0
        with tempfile.TemporaryDirectory() as t:
            for n,bits in enumerate(itertools.product((False,True),repeat=len(optional))):
                p=read(PROFILE)
                selected={m for m,enabled in zip(optional,bits) if enabled}
                p["modules"]=["Core"]+sorted(selected)
                if "Database" not in selected:
                    for e in p["environments"].values(): e["d1_id"]=None
                o=Path(t)/str(n)
                with self.subTest(modules=p["modules"]):
                    if "Sync" in selected and not {"Auth","Database"}<=selected:
                        with self.assertRaises(ValueError): render(p,o)
                        self.assertFalse(o.exists())
                        rejected+=1
                        continue
                    render(p,o)
                    for m,path in expected.items():
                        self.assertEqual((o/path).is_file(),m in selected)
                    self.assertEqual((o/"tests/database_test.py").is_file(),"Database" in selected)
                    self.assertEqual((o/"tests/monitor.test.mjs").is_file(),"Monitor" in selected)
                    self.assertEqual(read(o/"kit-profile.json"),p)
                    self.assertTrue((o/"src/index.mjs").is_file())
                    self.assertFalse((o/".github").exists())
                    self.assertFalse((o/".env").exists())
                    accepted+=1
        self.assertEqual((accepted,rejected),(40,24))

    def test_reject_unreviewed_targets_and_fields(self):
        p=read(PROFILE)
        for mutate in (
            lambda q:q.update(fixture=False),
            lambda q:q.update(modules=["Core","Core"]),
            lambda q:q.update(modules=["Core","Unknown"]),
            lambda q:q.update(api_token="synthetic-not-a-token"),
            lambda q:q["environments"]["staging"].update(worker="other-worker"),
            lambda q:q["environments"]["staging"].update(d1_id="10000000-0000-4000-8000-000000000001"),
            lambda q:q["environments"]["staging"].update(token="synthetic-not-a-token"),
        ):
            q=copy.deepcopy(p); mutate(q)
            with self.subTest(profile=q), self.assertRaises(ValueError): validate(q)

if __name__=="__main__": unittest.main()
