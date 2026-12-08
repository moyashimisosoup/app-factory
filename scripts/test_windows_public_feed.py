import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import build_windows_package as package
import windows_dist as w
import windows_public_feed as feed

EXAMPLE=Path(__file__).resolve().parents[1]/"templates/windows-distribution/app-dist.example.json"
class FeedTests(unittest.TestCase):
    def setUp(self):
        self.p=w.read_json(EXAMPLE)
        self.f={"schema_version":1,"owner":"example-owner","repo":"example-app","channel":"preview"}
    def release(self,ver="0.2.0"):
        return {"tag_name":"v"+ver+"-preview","draft":False,"prerelease":True,"assets":[
            {"name":"manifest.json","size":10,"state":"uploaded","digest":"sha256:"+"1"*64},
            {"name":self.p["app_id"]+"-update.zip","size":20,"state":"uploaded","digest":"sha256:"+"2"*64}]}
    def test_opt_in_no_network(self):
        with patch.object(feed,"api") as api:
            with self.assertRaises(w.ValidationError):feed.check(self.p,self.f,"0.1.0")
            api.assert_not_called()
    def test_highest_numeric_and_ignore_drafts(self):
        with patch.object(feed,"api",return_value=[self.release("0.2.0"),self.release("0.10.0"),dict(self.release("1.0.0"),draft=True)]):
            r=feed.check(self.p,self.f,"0.1.0",confirm_network=True)
            self.assertEqual(r["version"],"0.10.0")
            self.assertFalse(r["installation_authorized"])
    def test_no_newer_window(self):
        with patch.object(feed,"api",return_value=[self.release("0.1.0")]):
            self.assertEqual(feed.check(self.p,self.f,"0.1.0",confirm_network=True)["status"],"no-newer-in-checked-window")
    def test_digest_required(self):
        r=self.release();r["assets"][0]["digest"]=None
        with patch.object(feed,"api",return_value=[r]),self.assertRaises(w.ValidationError):
            feed.check(self.p,self.f,"0.1.0",confirm_network=True)
    def test_guard(self):
        for url in ("http://github.com/a","https://github.com.evil.invalid/a","https://user@github.com/a","https://github.com:444/a","https://github.com/a#fragment"):
            with self.subTest(url=url),self.assertRaises(w.ValidationError):feed.guard(url,feed.ASSET_HOSTS)
        self.assertEqual(feed.guard("https://release-assets.githubusercontent.com/a",feed.ASSET_HOSTS),"https://release-assets.githubusercontent.com/a")
    def test_bad_feed(self):
        for f in (dict(self.f,repo="../a"),dict(self.f,owner="evil/user"),dict(self.f,token="fake"),dict(self.f,channel="stable")):
            with self.assertRaises(w.ValidationError):feed.validate_feed(f)
    def test_download_trust_and_package_roundtrip(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);src=root/"build";src.mkdir();(src/self.p["exe"]).write_bytes(b"fictional")
            output=root/"source";package.build(self.p,src,[self.p["exe"]],output)
            files={p.name:p.read_bytes() for p in output.iterdir()}
            r=self.release()
            for a in r["assets"]:
                raw=files[a["name"]];a.update(size=len(raw),digest="sha256:"+hashlib.sha256(raw).hexdigest())
            md=hashlib.sha256(files["manifest.json"]).hexdigest()
            def mocked(url,hosts,max_bytes,**kw):
                raw=files[url.rsplit("/",1)[-1]]
                self.assertEqual(hashlib.sha256(raw).hexdigest(),kw["expected_sha"])
                Path(kw["destination"]).write_bytes(raw)
            with patch.object(feed,"api",return_value=r),patch.object(feed,"stream",side_effect=mocked) as stream:
                with self.assertRaises(w.ValidationError):feed.download(self.p,self.f,self.p["version"],"0"*64,root/"bad",confirm_network=True)
                stream.assert_not_called()
                self.assertFalse((root/"bad").exists())
                result=feed.download(self.p,self.f,self.p["version"],md,root/"download",confirm_network=True)
                self.assertEqual(stream.call_count,2)
                self.assertFalse(result["installation_authorized"])
