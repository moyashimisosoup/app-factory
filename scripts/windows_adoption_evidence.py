"""Offline per-release evidence checklist. No evidence retrieval or release authority."""
import argparse
import json
import re
from pathlib import Path

COMMON = (
    "source_and_toolchain_rights", "identity_and_legacy_compatibility",
    "build_and_artifact_integrity", "japanese_per_user_setup",
    "normal_save_exit_and_update", "rollback_and_data_compatibility",
    "failed_health_and_interruption_recovery", "uninstall_reinstall_data_retention",
    "windows_ci", "physical_non_admin_acceptance", "distribution_and_network_policy",
    "owner_release_review",
)
SIGNED = ("authenticode_chain_timestamp", "authenticated_manifest", "signing_provider_approval")
STATUSES = ("pending", "passed", "failed")
HEX40 = re.compile(r"[0-9a-f]{40}")
HEX64 = re.compile(r"[0-9a-f]{64}")
ID = re.compile(r"[a-z][a-z0-9-]{0,63}")
VERSION = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-[a-z0-9][a-z0-9.-]*)?")
REF = re.compile(r"(?:run:[1-9][0-9]*|record:[a-zA-Z0-9][a-zA-Z0-9._/-]{0,119})")
KEYS = {"schema_version", "app_id", "kit_commit", "app_commit", "version",
        "target", "artifacts", "gates"}

def require(condition, message):
    if not condition:
        raise ValueError(message)

def matches(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value) is not None

def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result

def read(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(65537)
    require(len(raw) <= 65536, "record too large")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs)

def required_gates(target):
    require(target in ("unsigned-preview", "signed-production"), "unknown target")
    return COMMON + (SIGNED if target == "signed-production" else ())

def new_record(app_id, kit_commit, app_commit, version, target):
    record = dict(schema_version=1, app_id=app_id, kit_commit=kit_commit,
                  app_commit=app_commit, version=version, target=target,
                  artifacts={"installer": None, "update_zip": None, "manifest": None},
                  gates={gate: {"status": "pending", "evidence": []}
                         for gate in required_gates(target)})
    validate(record)
    return record

def validate(record):
    require(isinstance(record, dict) and set(record) == KEYS, "invalid record fields")
    require(type(record["schema_version"]) is int and record["schema_version"] == 1,
            "unknown schema")
    require(matches(ID, record["app_id"]), "invalid app id")
    require(all(matches(HEX40, record[k]) and record[k] != "0"*40
                for k in ("kit_commit", "app_commit")), "immutable commit required")
    require(matches(VERSION, record["version"]), "invalid version")
    gates = required_gates(record["target"])
    require(record["target"] != "signed-production" or "-" not in record["version"],
            "production version must be stable")
    artifacts = record["artifacts"]
    require(isinstance(artifacts, dict) and set(artifacts) == {"installer", "update_zip", "manifest"},
            "invalid artifacts")
    require(all(v is None or (matches(HEX64, v) and v != "0"*64)
                for v in artifacts.values()), "invalid artifact digest")
    items = record["gates"]
    require(isinstance(items, dict) and set(items) == set(gates), "missing or unknown gates")
    for gate in gates:
        entry = items[gate]
        require(isinstance(entry, dict) and set(entry) == {"status", "evidence"},
                "invalid gate entry")
        require(entry["status"] in STATUSES, "invalid status")
        refs = entry["evidence"]
        require(isinstance(refs, list) and len(refs) <= 20 and
                all(matches(REF, ref) and ".." not in ref and not ref.endswith("/")
                    for ref in refs), "invalid evidence reference")
        require(len(set(refs)) == len(refs), "duplicate evidence reference")
        require((entry["status"] == "pending" and not refs) or
                (entry["status"] != "pending" and bool(refs)), "status requires matching evidence")

def assert_candidate(record, *, app_id, kit_commit, app_commit, version, target):
    validate(record)
    expected = dict(app_id=app_id, kit_commit=kit_commit, app_commit=app_commit,
                    version=version, target=target)
    require(all(record[key] == value for key, value in expected.items()),
            "candidate identity mismatch")


def summarize(record):
    validate(record)
    missing = [key for key, value in record["artifacts"].items() if value is None]
    pending = [key for key, value in record["gates"].items() if value["status"] == "pending"]
    failed = [key for key, value in record["gates"].items() if value["status"] == "failed"]
    return {
        "target": record["target"], "missing_artifact_digests": missing,
        "pending_gates": pending, "failed_gates": failed,
        "record_complete": not (missing or pending or failed),
        "evidence_independently_verified": False,
        "release_authorized": False,
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init")
    for name in ("app_id", "kit_commit", "app_commit", "version", "target"):
        init.add_argument(name)
    init.add_argument("output", type=Path)
    check = sub.add_parser("check")
    check.add_argument("record", type=Path)
    check.add_argument("--require-complete", action="store_true")
    for name in ("app-id", "kit-commit", "app-commit", "version", "target"):
        check.add_argument("--expect-"+name)

    args = parser.parse_args()
    try:
        if args.command == "init":
            record = new_record(args.app_id, args.kit_commit, args.app_commit,
                                args.version, args.target)
            with args.output.open("x", encoding="utf-8") as stream:
                json.dump(record, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
            return 0
        record = read(args.record)
        expected = {key: getattr(args, "expect_"+key) for key in
                    ("app_id", "kit_commit", "app_commit", "version", "target")}
        if any(value is not None for value in expected.values()):
            require(all(value is not None for value in expected.values()),
                    "all expected candidate fields are required")
            assert_candidate(record, **expected)
        result = summarize(record)
        print(json.dumps(result, indent=2))
        return 1 if args.require_complete and not result["record_complete"] else 0
    except (OSError, ValueError, TypeError, RecursionError):
        # Avoid echoing private evidence or paths to shared CI.
        print("Invalid or inaccessible acceptance record")
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
