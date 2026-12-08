# AF-Windows adapter contract (candidate)
## New apps
The new offline core in scripts/windows_update_core.py is a library, not an automatically distributed binary. Its trusted inputs are a validated profile, an owner/CI-controlled managed root, and a manifest SHA256 obtained independently from a trusted channel. The profile's signing policy remains unsigned-preview only: **a SHA256 copied from the same download is not authorization**. Signed production channels must use a separate reviewed manifest-signature and publisher verification provider. Never downgrade to unsigned. Do not embed PATs. No network or production signing is implemented here.

Installer-owned stable entry, managed update root and actual app data root are separate. Use a fresh managed root with initialize; use launch_entry as a context manager for the entire actual child lifetime (not a detached process). A standalone worker runs apply only after normal app exit/save; app integration supplies bounded isolated health callback. Health must not use real data or mutate the managed payload. Apply validates trust, ZIP, version, identity and receipt, stages in unique dir, journals pending, verifies staged hashes and health, renames, atomically commits active and previous. Rollback requires compatible data and explicit confirmation; high-water prevents normal updates below latest accepted version. Recover requires owner approval, preserves active/previous, quarantines any uncommitted promoted folder and leaves failed stage untouched. No automatic cleanup. OS lock excludes another cooperating launcher/updater process; this is not protection from malicious same-user modification or arbitrary detached process. Crash between operations is tested, not guaranteed durable across abrupt power failure. User data and settings are never passed into core; app adapter owns backup and migration. No actual production data migration supported.
 
## Existing apps: preserve current contract
| App | Evidence | Adapter requirements |
| --- | --- | --- |
| KOMU DESK (.NET) | public PR #39 db2b312, CI 47925674567; docs/INSTALLER.md and UPDATE.md | Keep original GUID, existing launcher redirect, asset names, LocalAppData roots, normal save/exit, opt-in network. Use common test checklist and packaging validation only where compatible; do not switch to new manifest or state path without migration and real A→B verification. |
| PDF Works (Python/PyInstaller) | public main 7199972a24ffdcda8b1a43f13a8febc815860150, docs/UPDATE.md | Preserve onedir EXE + _internal, existing SHA256SUMS/ZIP names, offscreen artificial-PDF health check, QSettings and active.txt, unsaved edit gating and bounded update check. Existing AGPL obligations apply; do not copy AGPL code into the shared kit or change its license. |
 
Both are documented adapters, not yet integrated or physically accepted. Their production release status must be checked independently. The new common format must not be imposed on existing releases. Use shared CI fixture and independent per-app adapter tests; app-specific code remains in its repo. Do not upload Private build output/logs to the public kit.
 
## Acceptance gates
- independently authorized manifest/expected publisher (production signer still pending), exact final package hash, immutable version
- initial installer and stable launcher actually wired to app, app save/exit and actual A→B→A; ordinary-user Windows device
- lock, bounded health, crash recovery, cancellation, disk space, tampered receipt/payload, data schema/backup, uninstall/reinstall, existing data/shortcuts and unrelated canaries
- review source rights, installer tool terms, signing service separately. No purchases, publication or existing app writes from this PR.
