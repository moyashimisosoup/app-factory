import unittest
from unittest.mock import patch
import configure_pages_actions as p

class PagesTests(unittest.TestCase):
    def setUp(self):
        self.name = "moyashimisosoup/sample-web"
        self.path = "/repos/" + self.name
        self.commit = "a"*40
        self.repo = {"id":123, "full_name":self.name, "private":False, "visibility":"public",
                     "archived":False, "has_pages":False, "default_branch":"main"}
        self.pages = None
        self.calls = []

    def api(self, token, method, path, payload=None):
        self.calls.append((method,path,payload))
        if path == self.path:
            return 200, dict(self.repo)
        if path == self.path+"/branches/main":
            return 200, {"commit":{"sha":self.commit}}
        if path == self.path+"/contents/"+p.WORKFLOW+"?ref="+self.commit:
            return 200, {"type":"file","path":p.WORKFLOW,"size":100}
        if path == self.path+"/pages":
            if method == "GET":
                return (404,None) if self.pages is None else (200,dict(self.pages))
            if method in ("POST","PUT"):
                self.assertEqual(payload, {"build_type":"workflow"})
                self.repo["has_pages"] = True
                self.pages = {"build_type":"workflow", "cname":"unchanged.example"}
                return (201,{}) if method=="POST" else (204,None)
        raise AssertionError("unexpected request")

    def go(self, **kw):
        args=dict(token="fixture-only",owner="moyashimisosoup",repo="sample-web",repo_id=123,
                  commit=self.commit,approval=self.name)
        args.update(kw)
        with patch.object(p,"api",side_effect=self.api):
            return p.configure(**args)

    def test_create_readback_and_idempotence(self):
        result=self.go()
        self.assertEqual(result["change"],"created")
        self.assertTrue(result["setting_verified"])
        self.assertFalse(result["deployment_verified"])
        self.assertEqual(self.go()["change"],"already-configured")
        self.assertEqual([c[0] for c in self.calls if c[0]!="GET"],["POST"])

    def test_legacy_requires_explicit_switch(self):
        self.repo["has_pages"]=True
        self.pages={"build_type":"legacy","cname":"unchanged.example"}
        with self.assertRaises(p.PagesError):
            self.go()
        self.assertTrue(all(c[0]=="GET" for c in self.calls))
        self.assertEqual(self.go(allow_legacy_switch=True)["change"],"switched")

    def test_approval_and_visibility_gate(self):
        with self.assertRaises(p.PagesError):
            self.go(approval="wrong")
        self.assertFalse(self.calls)
        self.repo.update(private=True, visibility="private")
        with self.assertRaises(p.PagesError):
            self.go()
        self.assertTrue(all(c[0]=="GET" for c in self.calls))

    def test_identity_and_ambiguous_404(self):
        with self.assertRaises(p.PagesError):
            self.go(repo_id=999)
        self.repo["has_pages"]=True
        with self.assertRaises(p.PagesError):
            self.go()
        self.assertTrue(all(c[0]=="GET" for c in self.calls))

    def test_missing_readback_never_reports_success(self):
        real=self.api
        def inconsistent(token, method, path, payload=None):
            result=real(token,method,path,payload)
            if method=="GET" and path==self.path+"/pages" and self.pages:
                return 200, {"build_type":"legacy"}
            return result
        with patch.object(p,"api",side_effect=inconsistent), self.assertRaises(p.PagesError):
            p.configure("fixture-only","moyashimisosoup","sample-web",123,self.commit,self.name)
