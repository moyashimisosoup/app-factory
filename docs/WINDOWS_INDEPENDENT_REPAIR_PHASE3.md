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
owned path type and simulated interruption. Still pending at the initial Phase 3 commit: external uninstall, shortcut/registration repair, one Setup entry, corrupt state/receipt recovery and direct upgrade from damaged active payload, per-user GUI validation. Subsequent candidates below address some of these. No new license grant, Basic sync,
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

## External uninstall candidate
For opt-in new installations, trusted normal Setup captures the generated Inno
uninstaller path, executable and deletion-log SHA-256, and optional message file
hash after a successful install (ssDone). Normal Setup reinstallation refreshes
these records; registry values are included in its own uninstall log.
The companion's explicit uninstall action checks default registered install,
intact runtime ownership, exact registered uninstaller command and recorded
hashes of executable/log/message, no reparse in install tree, and expected
shortcut targets before running the original Inno uninstaller. The worker
holds the managed lock during the call, does not need a working app or updater,
and never constructs deletion lists or recursively deletes data. The generated
uninstaller remains local evaluation (not independently signed); its local
receipt is not protection against hostile same-user changes. Corrupted uninstall
log/receipt, non-default path, changed shortcuts, or missing identity fail
closed. A damaged uninstaller itself is not reconstructed here. Standard OS
uninstall remains available under its existing semantics. Actual GUI
confirmation and ordinary non-admin physical PC use remain separate gates.
