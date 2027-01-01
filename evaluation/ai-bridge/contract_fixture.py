"""Experimental synthetic-only contract oracle, NOT an application or storage engine.
No network, real records, authentication, persistent writes or tool endpoint.
The existing app validator, transaction and AUTH/SYNC adapters remain authoritative.
"""
import copy
import hashlib
import json
import math
import re
from pathlib import Path
import uuid

SCHEMA = Path(__file__).with_name("draft-envelope.schema.json")
MAX_BYTES = 65536
MAX_DEPTH = 16
FORBIDDEN = {"__proto__", "prototype", "constructor", "owner", "owner_id",
             "record_id", "created_at", "recorded_at", "updated_at", "confirmed_at",
             "approval", "confirmed", "revision", "permission", "analysis_seen",
             "displayAllowed", "operation_id", "draft_id"}

class Rejected(ValueError):
    pass

def need(ok, message):
    if not ok:
        raise Rejected(message)

def pairs(items):
    result = {}
    for key, value in items:
        need(key not in result, "duplicate_key")
        need(key not in FORBIDDEN, "reserved_key")
        result[key] = value
    return result

def reject_constant(_):
    raise Rejected("nonfinite")

def check_tree(value, depth=0):
    need(depth <= MAX_DEPTH, "depth")
    if type(value) is dict:
        for key, child in value.items():
            need(type(key) is str and key not in FORBIDDEN, "reserved_key")
            check_tree(key, depth+1)
            check_tree(child, depth+1)
    elif type(value) is list:
        for child in value:
            check_tree(child, depth+1)
    elif type(value) is float:
        need(math.isfinite(value), "nonfinite")
        need(not value.is_integer() or abs(value) <= 9007199254740991, "unsafe_integer")
    elif type(value) is int:
        need(abs(value) <= 9007199254740991, "unsafe_integer")
    elif type(value) is str:
        need(not any(0xD800 <= ord(c) <= 0xDFFF for c in value), "invalid_unicode")
    else:
        need(value is None or type(value) is bool, "not_json")

def parse(raw):
    need(type(raw) is bytes and len(raw) <= MAX_BYTES, "size_or_type")
    try:
        value = json.loads(raw.decode("utf-8", errors="strict"),
                           object_pairs_hook=pairs, parse_constant=reject_constant)
        check_tree(value)
    except (UnicodeError, RecursionError, OverflowError, json.JSONDecodeError) as exc:
        raise Rejected("invalid_json") from None
    return value

def envelope(raw, expected):
    """Checks the exact pinned envelope subset, not a general JSON Schema validator."""
    value = parse(raw)
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    need(type(value) is dict and set(value) == set(schema["required"]), "envelope_fields")
    for name, rule in schema["properties"].items():
        v = value[name]
        if "const" in rule:
            need(v == rule["const"] and type(v) is type(rule["const"]), "contract_or_operation")
        elif rule["type"] == "string":
            need(type(v) is str and re.fullmatch(rule["pattern"], v) is not None, "identifier")
        elif rule["type"] == "object":
            need(type(v) is dict and len(v) <= rule["maxProperties"], "payload")
        else:
            raise Rejected("unsupported_schema_rule")
    need(tuple(value[k] for k in ("app_id","schema_id","schema_version")) == expected,
         "wrong_app_or_schema")
    return value

def fingerprint(value):
    # Evaluation-only deterministic Python serialization, NOT a cross-language
    # canonicalization standard. Production uses the reviewed app protocol.
    check_tree(value)
    return hashlib.sha256(json.dumps(value, ensure_ascii=True, sort_keys=True,
                                     separators=(",",":"), allow_nan=False).encode()).hexdigest()

class MemoryFixture:
    """Single-threaded test double for a trusted local UI and atomic store.
    No durability, IPC, adversarial process isolation or authentication.
    All scope and authorization inputs below are supplied by the test harness,
    never by the candidate JSON. Only synthetic adapters are permitted here.
    """
    def __init__(self, expected, validate, clock, authorize):
        self.expected, self.validate = expected, validate
        self.clock, self.authorize = clock, authorize
        self.drafts, self.records, self.receipts = {}, {}, {}
        self.revisions = {}

    def allowed(self, scope, action):
        need(self.authorize(scope, action) is True, "denied")

    def prepare(self, scope, raw):
        self.allowed(scope,"prepare")
        candidate = envelope(raw, self.expected)
        # The adapter must reject unknown domain keys and ambiguities.
        normalized = self.validate(copy.deepcopy(candidate["payload"]))
        need(type(normalized) is dict, "invalid_domain")
        digest = fingerprint(normalized)
        draft_id = uuid.uuid4().hex
        revision = self.revisions.get(scope,0)
        self.drafts[draft_id] = dict(scope=scope, payload=copy.deepcopy(normalized),
                                     fingerprint=digest, revision=revision,
                                     expires=self.clock()+300, confirmed=False,
                                     operation_id=uuid.uuid4().hex)
        return dict(draft_id=draft_id, preview=copy.deepcopy(normalized), fingerprint=digest,
                    revision=revision)

    def draft(self, scope, draft_id):
        d = self.drafts.get(draft_id)
        need(d is not None and d["scope"] == scope, "denied")
        return d

    def cancel(self, scope, draft_id):
        self.allowed(scope,"prepare")
        d = self.draft(scope,draft_id)
        need(d["operation_id"] not in self.receipts, "already_committed")
        del self.drafts[draft_id]

    def confirm_from_ui(self, scope, draft_id, shown_fingerprint):
        self.allowed(scope,"confirm")
        d = self.draft(scope,draft_id)
        need(self.clock() < d["expires"], "expired")
        need(d["fingerprint"] == shown_fingerprint, "preview_changed")
        need(self.revisions.get(scope,0) == d["revision"], "conflict")
        d["confirmed"] = True
        return d["operation_id"]

    def commit_from_ui(self, scope, draft_id, operation_id, shown_fingerprint, *, fail=False):
        self.allowed(scope,"commit")
        d = self.draft(scope,draft_id)
        need(d["operation_id"] == operation_id and d["fingerprint"] == shown_fingerprint,
             "operation_mismatch")
        need(fingerprint(d["payload"]) == d["fingerprint"], "preview_changed")
        prior = self.receipts.get(operation_id)
        if prior:
            return copy.deepcopy(prior)
        need(self.clock() < d["expires"], "expired")
        need(d["confirmed"], "not_confirmed")
        need(self.revisions.get(scope,0) == d["revision"], "conflict")
        need(fingerprint(self.validate(copy.deepcopy(d["payload"]))) == d["fingerprint"],
             "domain_changed")
        # Test failure before simulated commit; no partial writes. The real
        # adapter MUST use a durable transaction including its receipt.
        if fail:
            raise Rejected("simulated_storage_failure")
        new_revision = d["revision"]+1
        receipt = dict(status="committed", receipt_id=operation_id, revision=new_revision)
        self.records[operation_id] = copy.deepcopy(d["payload"])
        self.revisions[scope] = new_revision
        self.receipts[operation_id] = receipt
        return copy.deepcopy(receipt)

    def simulate_other_ui_write(self, scope):
        self.revisions[scope] = self.revisions.get(scope,0)+1

def analysis_fixture(scope, authorize, display_allowed, computed, selected):
    """Synthetic projection test: no data calculation and no app integration.
    Denied weather gate returns before inspecting any computed values.
    """
    need(authorize(scope,"analysis") is True and display_allowed is True, "denied")
    allowed = {"sample_count","sample_median"}
    need(type(selected) is list and len(selected) == len(set(selected))
         and set(selected) <= allowed, "unknown_metric")
    result = {}
    for key in selected:
        v = computed[key]
        need(type(v) in (int,float) and math.isfinite(v), "invalid_metric")
        result[key] = v
    return result
