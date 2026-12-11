# AF-Windows evaluation kit — adoption and acceptance

Scope: shared source and synthetic Windows verification; not a production release or a license/provider contract. The common package schema remains 0.1.0-prototype. Pin the exact reviewed Git commit, not a moving branch. A public source repository alone is not a grant of rights to redistribute all source/toolchain/third-party binaries. Review rights and tool terms before integrating in other distributed apps.

## Shared components
| Component | Source / responsibility |
| --- | --- |
| Profile & planning | scripts/windows_dist.py, render_windows_profile.py |
| Package generator | scripts/build_windows_package.py and .github/actions/windows-package/action.yml, explicit build allowlist |
| Installer | scripts/render_windows_installer.py, templates/windows-distribution/fixture.iss.tpl, evaluation Inno Setup 6 |
| Stable entry | scripts/render_windows_launcher.py, stable-launcher.cs.tpl |
| Offline update engine | scripts/windows_update_core.py, windows_update_worker.py, OS lock / journal / receipt / high-water / rollback |
| First installation | bundled initial ZIP and exact trusted digest; bootstrap through the worker |
| Public preview feed | scripts/windows_public_feed.py; explicit network authorization, no auto-apply |
| Signed policy | scripts/verify_windows_signatures.ps1; verify_windows_manifest.ps1; verification only |
| CI | .github/workflows/ci.yml; fixture tests on Ubuntu and Windows |
| Existing app adapters | WINDOWS_ADAPTER_CONTRACT.md; preserve current contracts |

## Required work for each Windows application
1. Determine new vs existing app, freeze app identity/GUID, stable entry and distinct per-user managed/data roots. Reuse existing installer/update format where necessary. Generate planning files without overwriting existing source.
2. Choose installer/toolchain after rights/terms review; build app and worker with pinned reviewed dependencies, record corresponding source/license notices. New-app profile includes installer and updater tasks even if offline.
3. Prepare explicit build allowlists and clean synthetic fixtures. For new common format, use package action at an audited immutable commit; call from own app CI after build. Private artifacts stay in private CI. Use public preview feed only with separate network consent; owner-authenticated offline path for Private.
4. Implement app-specific smoke mode, ensure bounded test with no production data and real process lifetime; normal save/exit before update. Data schema changes need separate migration/backup/rollback adapter.
5. Run initial install, same-path reinstall, actual A→B and rollback, failed health and interruption recovery, shortcut changes, data preservation, uninstall/reinstall with fictional canaries. Test ordinary non-admin Windows GUI and target OS/network policy separately. Avoid force-closing app. Check path/ownership collisions and release packaging.
6. Signed production requires approved provider, verified signer/chain/timestamp and independently authenticated manifest; no unsigned fallback. Verify every final artifact, rights and owner release approval. No actual signing or publish before separate authorization.

## Evidence and limits
- CI includes two independent compiled fictional apps using same worker, real evaluation Setup, native launcher, frozen PyInstaller worker, initial bootstrap, update, rollback, reinstall and data retention. No actual production app integration, regular-user physical test, or real public feed acceptance.
- Public release adapter tests use mocked network, bounded 30-release window and digest checks. Independent trusted digest must not be copied from the same source. Signed production policy is a separate gate.
- Detached CMS fixture verifies actual cryptographic signature, tamper/wrong pin/untrusted chain rejection without installing trust roots. Authenticode fixture verifies unsigned rejection. No positive actual public-trust provider result, contract, signature service or signed release.
- The worker uses explicit owner approval, trusted local root, cooperative locks; not a sandbox against same-user adversaries, arbitrary child detachment or guarantees after power loss. Uncommitted managed versions retained; no automatic deletion. Installer is evaluation-only and ownership/reinstall semantics for actual multi-file app must be reviewed. Inno commercial terms and toolchain distribution rights pending; PyInstaller documented exception does not license other components.
- App Factory Basic/Muse receives the same shared kit only after source/license/acceptance gate; no personal account settings, PAT or production Factory configuration copied.

## Evidence template per app (private where applicable)
- APP-ID / app repository / kit commit / app commit / profile / approved exceptions:
- CI run / tested OS and architectures / installer, ZIP, manifest digests:
- A/B/rollback/recovery/uninstall and canary evidence:
- Physical non-admin acceptance / signed policy evidence / data migration:
- Remaining blockers and next action; publication approved separately:

Managed root contract: %LOCALAPPDATA%/<app-id>/managed; version directories are under managed/versions. Initial installer path is separate and evaluation custom path is restricted to LocalAppData/Programs. Actual abrupt worker process exit after promotion is exercised in CI in addition to simulated exception; this is not a guarantee of atomic storage after power loss.

## 統合後の入口
[Windows Kit START HERE](WINDOWS_KIT_START_HERE.md) に固定評価基準と採用手順を集約。 [検収レコード](WINDOWS_ADOPTION_EVIDENCE.md) の候補照合と [既存アプリ監査](WINDOWS_EXISTING_APP_ACCEPTANCE.md) を利用する。正式な許諾・利用条件は [権利・署名判断](WINDOWS_RIGHTS_AND_SIGNING_DECISION.md) に従い別承認。

自作共通ソースの利用許諾は [限定MITの適用範囲](WINDOWS_LICENSE_SCOPE.md) を参照。対象外の第三者・アプリ・ツールの権利確認は引き続き必要。MIT通知の保持と実配布物の依存物確認を採用ゲートに含める。

## Independent recovery — required per-app acceptance
Apply [WINDOWS_INDEPENDENT_RECOVERY.md](WINDOWS_INDEPENDENT_RECOVERY.md). Add real external Setup recovery with application launch/update unavailable, same-version repair/reinstall, registered OS uninstall/reinstall, legacy migration, offline recovery and failure/data preservation tests. A fresh-install-only Setup is insufficient. These are target gates, not claims about the current evaluation kit. Record gaps per app.
