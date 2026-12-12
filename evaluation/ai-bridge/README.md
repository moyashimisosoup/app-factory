# AI Bridge synthetic contract oracle (E0)

This directory is an isolated, synthetic-only test fixture, not a production library.
Run from repository root: `python3 -m unittest discover -s scripts -p 'test_ai_bridge*.py' -v`.
No third-party dependency, credentials, network, external AI, durable storage, or actual app record.
The Python stdlib parser is a reference for rejection behavior (including duplicate keys).
The envelope check is deliberately limited to the pinned schema subset; a real adapter must
use a reviewed Draft 2020-12 validator and its own domain validator. No cross-language hash
compatibility is claimed. The in-memory store only models the expected UI/transaction
contract, not AUTH, SYNC, or durable atomicity; reuse the existing app paths instead.

Two fictional adapters demonstrate different payload shapes, not two real app integrations.
The analysis test models deny-before-projection and an allowlist; APP-040's actual
displayAllowed boundary and APP-038's actual engine/export must be tested in their own repos.
No real health/record data. No copying of app code or new license grant.
See [design](../../docs/AI_BRIDGE_EXPERIMENTAL.md) and [adoption review](../../docs/AI_BRIDGE_ADOPTION_REVIEW.md).
