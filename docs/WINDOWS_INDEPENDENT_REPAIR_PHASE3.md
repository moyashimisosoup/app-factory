# Independent recovery Phase 3 candidate

Opt-in local offline evaluation only. The signed companion now restores the
managed payload AND five receipt-owned fixed runtime files (launcher, worker,
profile, notices). Existing Setup installs a runtime ownership receipt when
the companion is requested. The outer signed Setup pins the runtime receipt
digest and payload manifest digest; installed ownership is not a trust anchor.
A fresh worker validates registration, default install root, managed identity,
receipt ownership and version, source hashes, reparse rejection and shared
lock. Never writes unrelated files or deletes data. Older runtime or different
same-version bundles are refused. Missing ownership record is a migration
case, not permission to overwrite.

The payload and runtime phases are sequential, with core lock per phase and
Setup mutex across the wizard; no whole-operation atomicity claim. Existing
launcher profile remains compatible with the same identity. File replacements
are individually atomic; retry with the exact original companion completes a
partial restoration. If a payload update has already succeeded, repeating the
same update verifies and repairs the exact accepted package and restores fixed
runtime rather than resetting high-water. Same-user hostile races are out of
scope. External rollback and interrupted update cleanup use the existing core.
Rollback does not downgrade the fixed runtime.

CI candidate: real signed companion from damaged managed app, worker and
launcher, update A to B with broken worker, same-version retry, downgrade
refusal, external recover/rollback, normal OS uninstall and data retention.
Fixed-runtime unit tests cover mismatched source, unknown/missing ownership,
owned path type and simulated interruption. Still pending: external uninstall
entry (requires verified uninstaller ownership), shortcut/registration repair,
one Setup entry, corrupt state/receipt recovery and direct upgrade from damaged
active payload, per-user GUI validation. No new license grant, Basic sync,
production, actual app mutation or paid services.

## Explicit recovery upgrade
The external maintenance update may accept a damaged current payload only when
the intact managed state, strict owned receipt, known paths and healthy retained
previous (if present) can be verified. No damaged file is executed or deleted.
A new version must still exceed high-water and pass the unchanged independent
manifest, archive, extraction and smoke gates. The damaged old version is not
selected as rollback target; a healthy previous is retained if available.
Ordinary apply, launch and rollback remain strict. External recover can clear a
failed pending transaction under the same ownership constraints. Missing or
corrupt pointer/receipt and unknown paths remain fail-closed. A signed C
fixture upgrades a damaged A after rolling back from healthy B, then rolls
back C to B. This covers recovery without lowering trust gates.
