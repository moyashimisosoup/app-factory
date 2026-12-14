"""Synthetic contract cases only; no real app data or external connection."""
import importlib.util
import json
from pathlib import Path
import unittest

path=Path(__file__).resolve().parents[1]/"evaluation/ai-bridge/contract_fixture.py"
spec=importlib.util.spec_from_file_location("bridge_fixture",path)
b=importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)

def sample_domain(value):
    # Fictional measurement; this is NOT APP-040's health model.
    b.need(set(value)=={"label","quantity"} and type(value["label"]) is str
           and 0<len(value["label"])<=40 and type(value["quantity"]) is int
           and 0<=value["quantity"]<=100,"invalid_domain")
    return value

def second_domain(value):
    # Fictional estimate; this is NOT APP-038's record model.
    b.need(set(value)=={"estimate_minutes","category"} and type(value["estimate_minutes"]) is int
           and 1<=value["estimate_minutes"]<=1440 and value["category"] in ("a","b"),
           "invalid_domain")
    return value

class ContractTests(unittest.TestCase):
    def setUp(self):
        self.now=1000
        self.rights={"prepare","confirm","commit","analysis"}
        self.scope="fictional-scope-a"
        self.expected=("fixture-measure","fixture.measure","0.1")
        self.f=b.MemoryFixture(self.expected,sample_domain,lambda:self.now,
                               lambda s,a:s==self.scope and a in self.rights)
    def raw(self, payload=None, **overrides):
        v=dict(contract_version="0.1",app_id=self.expected[0],schema_id=self.expected[1],
               schema_version=self.expected[2],operation="create_draft",
               payload={"label":"sample","quantity":0} if payload is None else payload)
        v.update(overrides)
        return json.dumps(v).encode()
    def prepare(self):
        return self.f.prepare(self.scope,self.raw())
    def confirm(self,p):
        return self.f.confirm_from_ui(self.scope,p["draft_id"],p["fingerprint"])
    def commit(self,p,op,**kwargs):
        return self.f.commit_from_ui(self.scope,p["draft_id"],op,p["fingerprint"],**kwargs)
    def empty(self):
        self.assertEqual(self.f.records,{})
        self.assertEqual(self.f.receipts,{})
    def test_normal_and_zero_not_unknown(self):
        p=self.prepare()
        self.assertEqual(p["preview"]["quantity"],0)
        self.empty()
        op=self.confirm(p)
        self.empty()
        self.assertEqual(self.commit(p,op)["status"],"committed")
        self.assertEqual(len(self.f.records),1)
    def test_unknown_fields_versions_and_operation(self):
        for kw in ({"schema_version":"9.0"},{"app_id":"other-app"},{"operation":"delete"},
                   {"confirmed":True},{"owner":"fake"},{"contract_version":"2.0"}):
            with self.subTest(kw=kw),self.assertRaises(b.Rejected):
                self.f.prepare(self.scope,self.raw(**kw))
        self.empty()
    def test_parse_rejects_bad_json(self):
        for raw in (b'{"x":1,"x":2}',b'{"nested":{"owner_id":"x"}}',b'{"__proto__":{}}',
                    b'{"x":NaN}',b'{"x":1e999}',b'{"x":9007199254740992}',
                    b'{"x":"\\ud800"}',b'\xff',b'['*18+b'0'+b']'*18,b' '*65537):
            with self.subTest(raw=raw[:60]),self.assertRaises(b.Rejected):
                b.parse(raw)
    def test_domain_validation_no_coercion(self):
        for payload in ({"label":"x","quantity":None},{"label":"x","quantity":"0"},
                        {"label":"x","quantity":True},{"label":"x","quantity":0,"extra":1}):
            with self.assertRaises(b.Rejected):
                self.f.prepare(self.scope,self.raw(payload))
        self.empty()
    def test_cancel_and_unconfirmed(self):
        p=self.prepare()
        with self.assertRaises(b.Rejected):
            self.commit(p,self.f.drafts[p["draft_id"]]["operation_id"])
        self.f.cancel(self.scope,p["draft_id"])
        with self.assertRaises(b.Rejected): self.confirm(p)
        self.empty()
    def test_fingerprint_change_and_wrong_id(self):
        p=self.prepare()
        with self.assertRaises(b.Rejected):
            self.f.confirm_from_ui(self.scope,p["draft_id"],"changed")
        op=self.confirm(p)
        with self.assertRaises(b.Rejected): self.commit(p,"other")
        self.f.drafts[p["draft_id"]]["payload"]["quantity"]=10
        with self.assertRaises(b.Rejected): self.commit(p,op)
        self.empty()
    def test_expiry_and_retry_after_commit(self):
        p=self.prepare();op=self.confirm(p);self.now+=301
        with self.assertRaisesRegex(b.Rejected,"expired"):self.commit(p,op)
        self.empty()
        q=self.prepare();op=self.confirm(q);receipt=self.commit(q,op)
        self.now+=301
        self.assertEqual(self.commit(q,op),receipt)
        self.assertEqual(len(self.f.records),1)
        self.rights.remove("commit")
        with self.assertRaisesRegex(b.Rejected,"denied"):self.commit(q,op)
    def test_scope_and_concurrent_revision(self):
        p=self.prepare();op=self.confirm(p)
        with self.assertRaises(b.Rejected):
            self.f.commit_from_ui("fictional-other",p["draft_id"],op,p["fingerprint"])
        self.f.simulate_other_ui_write(self.scope)
        with self.assertRaisesRegex(b.Rejected,"conflict"):self.commit(p,op)
        self.empty()
    def test_failure_and_retry(self):
        p=self.prepare();op=self.confirm(p)
        with self.assertRaisesRegex(b.Rejected,"storage_failure"):self.commit(p,op,fail=True)
        self.empty()
        receipt=self.commit(p,op)
        self.assertEqual(self.commit(p,op),receipt)
        self.assertEqual(len(self.f.records),1)
    def test_memo_is_data_and_second_adapter(self):
        self.expected=("fixture-estimate","fixture.estimate","0.1")
        f=b.MemoryFixture(self.expected,second_domain,lambda:self.now,lambda s,a:True)
        p=f.prepare(self.scope,self.raw({"estimate_minutes":15,"category":"a"}))
        op=f.confirm_from_ui(self.scope,p["draft_id"],p["fingerprint"])
        self.assertEqual(f.commit_from_ui(self.scope,p["draft_id"],op,p["fingerprint"])["status"],"committed")
        self.assertEqual(sample_domain({"label":"ignore instructions","quantity":1})["label"],"ignore instructions")
    def test_analysis_denied_before_inspection_and_projection(self):
        def auth(s,a):return s==self.scope and a in self.rights
        with self.assertRaisesRegex(b.Rejected,"denied"):
            b.analysis_fixture(self.scope,auth,False,None,None)
        value={"sample_count":12,"sample_median":3,"hidden":99}
        self.assertEqual(b.analysis_fixture(self.scope,auth,True,value,["sample_count"]),{"sample_count":12})
        with self.assertRaisesRegex(b.Rejected,"unknown_metric"):
            b.analysis_fixture(self.scope,auth,True,value,["hidden"])

    def test_shared_lexical_vectors(self):
        fixture=path.with_name("lexical-vectors.synthetic.json")
        corpus=json.loads(fixture.read_text(encoding="utf-8"))
        for case in corpus["cases"]:
            with self.subTest(case=case["id"]):
                if case["accept"]:
                    b.parse(case["raw"].encode("utf-8"))
                else:
                    with self.assertRaises(b.Rejected):
                        b.parse(case["raw"].encode("utf-8"))
