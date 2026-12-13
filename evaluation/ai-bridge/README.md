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

## E3a independent JavaScript boundary candidate

`boundary.mjs` is a dependency-free ES module, version 0.1.0-experimental, independently
authored in Factory from the agreed contracts and synthetic vectors. Run
`node --test evaluation/ai-bridge/boundary.test.mjs` with Node 22.
It provides parseCandidate, parseEnvelope and checkedInstant. It does not provide
a general JSON Schema validator, auth, a storage transaction, a browser UI or a
remote connection. It preserves null, original wall time and offset, rejects
duplicates/unsafe keys, bounds input and depth, and checks explicit app/schema
routing. Numeric parsing uses JS Number, not arbitrary precision decimal.
UTC is explicitly accepted in addition to named zones; actual tzdata depends on runtime.
The app owns additional reserved keys, time/year/ordering policy, domain validation,
confirmation, display permissions and all durable writes. Object output has null
prototype; callers must not execute or HTML-render input strings.
The two real app evaluation adapters remain unchanged. Do not treat this
as a production SDK, grant or shared-runtime adoption. No new license or package,
no dependency installation for the candidate, no copying of app code. Review rights
and pin exact source/fixtures before any cross-repo use; keep the existing
app adapter as rollback. Browser and actual two-app import tests remain required.

Browser smoke: `python3 scripts/verify_ai_bridge_browser.py` with installed Chrome.
Uses a temporary profile and loopback HTTP allowlist serving only synthetic fixtures;
no external AI, external endpoints, app storage or real data. Browser imports the exact
same module and checks all 31 vectors plus routing and DST. This is not actual app UI testing.

## E3b read-only portability experiment

The dedicated workflow checks out two fixed public app revisions owned by the same
owner. It verifies HEAD, Git blob identities and clean working trees. The Factory-only
test substitutes just the boundary functions and envelope gate in the verified adapter
text **in memory**, then compares the original and substituted adapters against the
same synthetic inputs and existing app models. Neither app checkout is modified;
nothing is vendored, pushed, uploaded or deployed. This is not a production loader.
UTC support remains off in the app compatibility wrappers, and each app's time limits
and reserved keys are retained. The test is intentionally pin-bound; a new upstream
revision must be reviewed before changing anchors or pins. The workflow is path-scoped
so unrelated Factory PRs do not depend on these app checkouts.
The repos have no detected general license; this is owner-directed evaluation, not a
new license grant or redistribution authorization. Persistent shared-module adoption
remains blocked on an explicit rights decision. No runtime network fetch is proposed.

E3c: draft-controller.mjs models one ephemeral local acceptance slot; no storage or receipt. aggregate-projector.mjs models explicitly selected precomputed aggregates with allowlisted metrics, unit/denominator and small-sample suppression. Synthetic tests: node --test evaluation/ai-bridge/controllers.test.mjs. Trusted UI and app-owned authorization/transaction are required; no production adoption or license grant.

## Commit & Receipt synthetic evaluation

The trusted UI passes `confirmationScope(context)` to the draft controller on
prepare and accept. The binding encodes the app, actor and scope within the
draft controller's 128-character limit. The UI passes the acceptance snapshot
directly to `confirm`. Confirmation saves an app-generated operation ID and
the reviewed snapshot for five minutes. It returns an operation reference for
the app to retain through reload. The app must derive actor and scope from its
trusted session, and invalidate uncommitted confirmations when consent is revoked.

`commit` accepts the operation ID and its bound draft ID. The stored snapshot
is the input to the existing writer. The transaction checks the current
revision and permission, then saves the record and versioned receipt together.
Only a completed transaction yields a confirmed save. An interrupted or
uncertain response can be reconciled through authorized `getReceipt` or retry
with the same reference. A committed retry returns the original receipt even
after expiry or a subsequent write. Cancelled and committed references remain
reserved. A fresh confirmation of equivalent content yields an advisory
`duplicateWarning` before the write. The UI can show the warning and let the
user proceed or cancel the confirmed operation. Commit rechecks the warning
and includes it in the receipt. The operation ID is independent of content similarity.

The transaction adapter scopes operation lookups to the app, actor and scope.
It must serialize with all writers of the target data, including the ordinary
UI, and resolve only after the storage commit. It exposes `getOperation`,
`getOperationForDraft`, `putOperation`, `getRevision`, `hasSimilarContent`
and `writeRecord` within that boundary. The existing writer owns domain
validation and the expected/next revision transition. Any adapter exception
before commit rolls back both record and receipt. Retention and backup must
preserve receipt-to-operation bindings for the supported retry window, and
remove expired draft payloads under the app's own retention policy.

- APP-040 can use the existing IndexedDB record/receipt transaction and
  revision check. The app's current same-content rejection needs its own
  acceptance decision before an advisory warning is enabled.
- APP-038 can use the existing serialized local writer. Its isolated SYNC
  provides a separate CAS/revision and receipt reference. Cross-storage commits
  need an explicit atomicity design before either path can promise this contract.
- The Node fixture uses a serialized in-memory transaction for failure
  injection. The Chrome fixture uses a separate loopback origin and a
  temporary profile. It exercises abort after writing the record and receipt,
  same-operation replay across independent IndexedDB connections, conflict
  with a direct writer, and receipt retrieval after a document reload. Real
  identity, consent and the two app integrations require separate acceptance.

Run `node --test evaluation/ai-bridge/commit-receipt.test.mjs` from the
Factory root. Run `python scripts/verify_ai_bridge_browser.py` for the two
Chrome checks. Use `--chrome` if the executable is outside PATH. Both
fixtures use synthetic records exclusively.
