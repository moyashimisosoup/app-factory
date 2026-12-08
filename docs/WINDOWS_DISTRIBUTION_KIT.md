# Windows Distribution Kit v0.1 設計・実装履歴

現在の入口は [START HERE](WINDOWS_KIT_START_HERE.md)。以下の時系列の設計・未実装記述は過去の工程を示し、現在の状態は評価基準・検収文書を優先する。
目的：Windowsデスクトップとして採用するアプリは原則Installer + Updater + CIを標準開発タスクとし、配布仕様だけでなく再利用できる実装を育てる。Webアプリには不要。例外（portableのみ、完全offline、Store等）は理由と承認を記録。既存アプリを無断変更しない。

## 構成案（契約試作のみ実装、installer/updater未完成）
- Installer Kit: 日本語Inno Setup template候補・安全なpath/ownership関数・アプリ個別設定からの生成。NSIS adapterも評価。ライセンス確定が採用ゲート。
- Updater Kit: 共通更新契約、署名/manifest検証、ダウンロード・stage・切替・health check・旧版保持・復旧。アプリのUIやデータschemaはadapter。新規では既存OSSの利用を優先、独自coreは不足要件のみ。各アプリ同梱のバージョン固定部品（常駐全アプリ管理サービスにはしない）。初期段階は既存updaterをそのままadapter化。自動確認、適用時確認、ネット禁止モードを区別。
- Signing Kit: unsigned-preview、OSS署名、private署名のpolicy。共通の検査とprovider adapterのみ、秘密は各repo/所有者の保護環境に分離。provider・費用・ライセンスは別途承認。
- CI Kit: 共通PowerShell fixture、artifact構成・署名・manifest・install/update/uninstall検査、再利用workflowの候補。アプリのbuild/runtime/smoke/data fixtureはhooks。CIの成果物を自動公開しない。
- 初期化プロファイル: Windows採用時に README/AGENTS/配布設計、app-dist設定、CI、installer/updater adapter、検収表を追加するタスクをロードマップに自動/半自動生成。導入は既存の認証済みGitHub接続を使用し作成専用PATを拡張しない。
- UI: 更新確認、進行状況、失敗/再試行、適用可否、旧版へ戻す、データ保護の共通UX。稼働中・未保存データ・処理中の更新を拒否。完全offline案件は署名済みファイルの手動適用経路。

## 個別設定の契約（案）
app_id（内部安定ID）、display_name、publisher、installer_guid、exe、architecture、min_os、version_display/version_numeric、install/data/update root、mutex、desktop_default、startup_default、update_adapter、channel、distribution_source、signing_policy、data_schema/rollback_policy、build/smoke/fixture hooks。秘密・PAT・実データを含めない。登録時に重複GUID等を検証。設定schemaと共通kit versionを固定する。

## 再利用と更新の方式
最初はApp Factory本体に非実行の仕様と小さな汎用templateを置き、共通部品が2アプリで検証された後に独立Repo候補（windows-distribution-kit、作成は別承認）。各アプリは監査済みtag/commitで固定し、必要ならvendor snapshot。外部workflowは不変commit参照、権限最小。Private repoから公開kitの参照は可、Private情報やartifactを公開kitへ送らない。共通kitの更新は個別PR→CI→承認で取り込む。アプリの利用者向け更新とは区別。友達のApp Factory Basicにも将来は任意Windows profileとして渡す（配布条件確定後）。設定や既存アプリの秘密を引き継がない。

## OSSと既存成果の比較
- KOMU DESK PR #39: 日本語・custom path・per-user・安定起動点・既存ZIP維持に適した参照。app固有パス/GUID/データ保全は汎用化前に分離。実機受入と実際のA→B更新が必要。
- [Velopack](https://docs.velopack.io/packaging/installer): installer/updater統合、新規アプリ候補。Windows Setupはone-click、MSI/CLIで配置指定。日本語ウィザードの選択肢、強制終了挙動、データ保全・旧版復旧・ライセンスを比較検証してから採用。
- [WinSparkle](https://winsparkle.org/guides/getting-started/): signed appcast/C APIを持つupdater候補。installerと接続、旧版保持・rollbackは別検証。APP-033の既存方式も最新Repo確認後に再利用候補として比較。
- [NSIS](https://nsis.sourceforge.io/License): installerの別候補。日本語・per-user・安全なuninstallとlicense確認。既存実装の再利用性と維持コストを比較。
- 汎用化の原則: 既存アプリで動くupdaterを置き換えない。共通CIと設定schemaから始め、必要に応じてadapter、将来的に共通worker。フレームワーク依存を増やしすぎない。

## 実装ロードマップ・採用ゲート
M0 設計レビュー（本PR）→ M1 KOMU DESK実機・旧版→新版/失敗復旧・non-admin、installer tool条件確認 → M2 設定schema/installer template/共通検査を架空最小アプリで試作（署名なし、公開なし）→ M3 既存updater adapterと署名付き更新契約、actual A→B、rollback → M4 第二の既存アプリ（PDF Works候補）の特性を調査して明示承認のもと導入 → M5 2アプリの検収後に共通版を固定、App FactoryのWindows profile導入ルールをmain採用、Basic連携はライセンス確定後 → M6 署名provider審査・契約・実署名・正式配布（各別承認）。
完了条件：各アプリのcommit/CI/asset/実機/残課題を独立記録。プレビューと正式配布を区別。ライセンス・署名・公開は未承認のまま自動実行しない。新Repo作成はApp Factory申請と追加承認が必要。

## M2先行試作（2026-12-08）
- [架空設定と実行方法](../templates/windows-distribution/README.md)、[検証CLI](../scripts/windows_dist.py)、[テスト](../scripts/test_windows_dist.py)。schema v1を厳格検証、安定ID/GUID、数値版、per-userの分離領域、起動/登録識別子、配布ゲートを読み取り専用で生成。アプリごとのGUID一意性は採用時に照合。
- 更新ZIPの契約をオフラインで検証。app/version/channel/arch、hash/size、降格、CRC、パストラバーサル・Windows予約名・大文字小文字衝突・リンク・容量を検査。結果はintegrity-only、authenticity_verified=false、installation_authorized=false。実ファイル抽出や起動はなし。署名付き配布や旧版復旧を実装したとは扱わない。
- Windows CIを追加。架空fixtureのみで既存Factoryの作成フローには触れない。実インストーラー生成はツール条件確認、実アップデートはM3 adapter検証の後。APP-034の既存形式は変更しない。

## M2/M3 isolated fixture implementation candidate
- A new offline lifecycle fixture stages validated synthetic ZIP bytes into a new version folder, commits an atomic state pointer after a synthetic health check, preserves the previous version and supports explicit rollback. Real package authentication, interprocess locking, crash-safe recovery, real app health handshake, network feeds, app-owned cleanup and production updater remain separate. No executable from the ZIP is launched.
- Inno Setup adapter renders a Japanese/English per-user installer for a single fictional executable; CI attempts actual compilation, custom location under LocalAppData/Programs, occupied/data path rejection, HKCU/shortcut registration, launch and uninstall with canaries. Fresh dedicated fixture folder only; no production reinstall, arbitrary drive, multipayload, or app migration. The test is on a hosted runner, not evidence of normal-user real device acceptance.
- Inno official terms (https://jrsoftware.org/inno-setup/purchase/terms) distinguish evaluation from production; evaluation only, no purchase or production adoption. No new license or contract. Existing applications and public release unchanged. PR #29 overlaps the specification; #28 is implementation candidate and should be reconciled before merge.

## 追加の共通化候補
新しいアプリ向けの設定・計画・検収表の生成器を実装（新規ディレクトリのみ）。2つの架空アプリの名前空間分離、インストーラー生成器の入力検査、実際にコンパイルした架空A/B/Cの起動と復旧試験をCIへ追加。これらは共通基盤の受入候補であり、正式な配布ランチャーや署名付きネットワーク更新の完成ではない。現段階は評価用限定。実アプリ移行、署名・契約・ライセンス変更なし。

## 更新ZIP生成契約
ビルド成果物の明示的allowlistから共通の更新ZIP/manifestを生成する。既存ファイルの上書き、リンク/再解析点、危険な名前、明白なデータ領域、重複、容量超過を拒否。アーカイブを再検査し、署名されていない評価用であることを明示。入力は信頼済みの停止中CIビルド領域であり、競合する攻撃的なローカルプロセスの隔離機構ではない。認証・署名・実用アップデーターへは直結しない。

## Shared offline update engine candidate
[Adapter contract](WINDOWS_ADAPTER_CONTRACT.md): independently trusted manifest digest, OS lock, per-version receipts, pending journal, atomic state pointer, quarantine recovery, explicit rollback and high-water checks. New core is offline and unsigned-preview only. Existing .NET/Python app contracts reviewed without changing them. Production signing, network feed, standalone packaged worker/launcher, real app integration and physical acceptance remain separate.

## 共通基盤の評価受入
最新の構成と段階採用は [WINDOWS_KIT_ACCEPTANCE.md](WINDOWS_KIT_ACCEPTANCE.md)。独立ワーカーEXE、固定ネイティブランチャー、初回bootstrap、再インストール、公開feedの確認/取得adapter、署名検証ゲートを追加。署名provider未契約、正式配布未承認、既存実アプリ移行なし。
