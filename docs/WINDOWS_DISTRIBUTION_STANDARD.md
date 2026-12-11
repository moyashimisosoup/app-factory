# Windowsアプリ共通配布仕様 v0.1 評価基準
2026-12-08 JST / 標準開発タスク採用・評価実装統合済み。正式配布・実アプリ移行・署名契約・ライセンス変更は未承認。実装済み範囲と入口は [START HERE](WINDOWS_KIT_START_HERE.md)。下記は目標要件も含む。

## 参照証拠
APP-034 [PR #39](https://github.com/yama-books/komu-desk/pull/39) HEAD db2b312eb5056baa1ea1fc65583cdc7f98d58547、未マージ。[CI 47925674567](https://github.com/yama-books/komu-desk/actions/runs/47925674567) 6/6成功。Windows publish、両OS core、更新ZIP互換、アウトバウンド遮断smoke、Inno Setup生成、配置拒否、HKCU・リンク、起動、再インストール、アンインストール、架空データ保全、draft asset生成を確認。[仕様](https://github.com/yama-books/komu-desk/blob/db2b312eb5056baa1ea1fc65583cdc7f98d58547/docs/INSTALLER.md)・[installer](https://github.com/yama-books/komu-desk/blob/db2b312eb5056baa1ea1fc65583cdc7f98d58547/installer/KOMU-DESK.iss)・[検査](https://github.com/yama-books/komu-desk/blob/db2b312eb5056baa1ea1fc65583cdc7f98d58547/installer/verify-installer.ps1)を読戻し。旧版保持の孤立ディレクトリ試験は成功。実際の新旧版間更新・復旧・非管理者実機GUI・組織端末ポリシー・署名は未検証。Setup NotSignedはPR報告。draftと公開を区別。preview文字列を数値VersionInfoに入れて初回失敗したため数値と表示版を分離。

## インストーラー（Windowsデスクトップの標準）
- 日本語必須、英語任意。per-user、UAC昇格要求なし、HKCU登録。既定 %LOCALAPPDATA%\Programs\<AppName>、専用の書込可能な固定ローカルフォルダ選択。スタートメニュー登録、デスクトップ任意（初期案ON）、ログオン自動起動任意（初期案OFF）、起動任意。組織ポリシーを迂回しない。
- app ID/GUID、publisher、exe、mutex、registry、install/data/update root、arch、channelを個別設定。IDは更新・再インストールで安定。他アプリからコピー禁止。数値版と表示版を分離。
- パス正規化・実パス・所有/書込可否、固定ドライブ、空の専用先か真正な登録先を検証。UNC、ネットワーク、ルート、システム、データや更新領域と重複、無関係非空先、reparse point/junction/symlink、予約名を拒否。登録済み先の子も検査。競合を完全防止したと扱わない。無関係ファイル・リンクを上書き/削除しない。
- 同一IDで再インストール、登録先と実アプリ同一性を確認。稼働中は終了案内、強制停止なし。managed版も含めた降格防止。移設は検証済み手順。旧portable版のデータを無断移行しない。
- 安定した起動点を維持し日常更新をupdaterへ委譲。KOMU DESKのredirectは候補。初回Setupと更新物を同一検証済みpublishから生成、既存ZIP契約は維持。

## 更新・データ保全
- install root（installer-owned安定起動点）/update root（managed版、stage、metadata）/data root（設定、DB、資格情報、backup）を分離。アプリ別にパスとデータschemaを明記。アプリ外通信は許可範囲だけ。offline/manual import経路も検討。Private配布に公開URL・埋込PATを使用しない。本人認証済み配布元、組織内配布又は検証済みoffline bundleを選択。
- app ID、arch、channel、version、最小対応版、length、SHA256を検証。HTTPSや同一配布元のhashだけで真正性保証としない。signed channelは信頼された発行元/署名付きmanifest等を検証し未署名fallbackを拒否。更新署名鍵とAuthenticodeの役割を分離。鍵更新は承認済み移行手順。
- ZIP traversal/絶対パス/link/過大展開/ディスク不足/破損を拒否。隔離stage、同一volumeの安全切替、排他、途中停止復旧、health check、新版起動成功後確定。稼働中の版は上書きせず確認済み旧版を最低1つ保持。失敗時に旧版へ復旧。旧版非互換のデータschemaはバックアップ・復元又は互換性を検証してから切替。
- 通常uninstallはinstaller-ownedファイル、自身のリンク・HKCU登録だけ。設定・データ・backupは既定保持。KOMU DESKはmanaged版も保持。残留パス・容量・再インストール・起動経路を明示。managed版掃除は所有manifest/パス再検査に基づく別操作。データ完全削除は別確認・backup案内。任意フォルダ再帰削除禁止。

## CIと配布
Setup.exe、既存互換更新ZIP（adapter固有の場合はその形式）、最終バイトSHA256、release metadataを生成。draft→承認→公開。PRに署名秘密なし。Windows hosted runner、Privateでは必要に応じて隔離self-hosted runner（業務データのある日常PCを使わず外部PRを実行しない）。Private成果物・ログを公開Repoへ出さない。toolchain/共通部品version固定、provenance記録。
必須検査: publish機密混入なし、日本語Setup、数値version、既定/空白日本語custom path、占有/禁止/link拒否、HKCU/Start/Desktop/Startup選択と解除、非昇格、installed smoke、実旧版→新版更新→再起動、安定リンク・旧版・データ保全、破損/署名不正/中断/health失敗と復旧、同時起動/降格、reinstall/uninstall、架空data・無関係canary、managed版残留、署名済みchannelの署名・発行元・timestamp。skipは合格ではない。実機の通常ユーザーGUI、組織端末ポリシーは別。Windows 11 x64を初期候補としOS/arch対応表を個別宣言。
## 署名（未契約）
- OSS: [SignPath Foundation](https://signpath.org/terms.html) 無料候補。OSI承認ライセンス、既存release、非proprietary、保守・審査・本人チームの手動承認等が必要。Public RepoだけではOSSではない。Privateへの流用不可。
- Private/非OSS: [Microsoft Artifact Signing](https://learn.microsoft.com/en-us/azure/artifact-signing/quickstart) Public Trustの日本組織対応と個人の地域制限を確認。日本の個人は認証局の個人対応証明書/クラウドHSM等を候補に見積・本人確認・発行者表示を別承認。Private Trustは管理端末に信頼設定が必要。Store/MSIXは別プロファイル。自己署名は隔離検査又は正当に管理された端末向け。
- 共通化はadapter、allowlist、検証、監査、release gate。全アプリ・利用者に同じ鍵を配布しない。同一所有者の共通契約もprovider条件次第。OIDC等短命資格、署名専用保護環境、対象repo/ref制限、手動承認、Private artifact外部送信は別承認。PR/forkに秘密なし。
- build→自作PE(EXE/DLL/updater/launcher)署名→検証→ZIP/installer/uninstaller生成・署名→Setup署名→最終検証→hash/manifest→draft→公開。第三者binary署名を上書きしない。署名対象はprovider規約で確認。期待publisher、信頼chain、timestamp検証失敗で停止。鍵失効/更新手順。
- [SmartScreen](https://learn.microsoft.com/windows/apps/package-and-deploy/smartscreen-reputation) 警告消失保証なし、EVも例外でない。警告を無効化しない。
- [Inno Setup商用利用案内](https://jrsoftware.org/inno-setup/purchase)・[条件](https://jrsoftware.org/inno-setup/purchase/terms)を確認。業務/組織/CI利用とversionの条件を確定するまでは正式な共通採用・契約を行わない。[NSIS license](https://nsis.sourceforge.io/License)も比較。

## 設計案 #29 との整理
PR #29は先行設計資料。実装と受入の正本候補はPR #28の本仕様・WINDOWS_DISTRIBUTION_KIT.md・WINDOWS_ADAPTER_CONTRACT.md・WINDOWS_KIT_ACCEPTANCE.mdに集約。設計重複のまま別々のコードを導入しない。実用採用前に下記の評価と外部条件を検収。

## 先行設計 #29 の補足要件（未実装部分を含む）
- 更新確認は既定OFF、手動可、適用は明示承認。ダウンロード実バイトと検証/展開/起動段階をUIで区別し、キャンセル/タイムアウト時は旧版継続。初回アンカーと直前正常版を保全。実アプリの起動ready handshake、更新と削除の排他、ディスク不足、所有権・競合の検収を行う。
- build→依存一覧/SBOM→承認された署名→最終Setup/ZIP/manifest hash→検収→draft→別承認公開。署名で変わる最終バイトを検査する。既存アプリのdata schema、鍵更新/失効、配布元とチャンネル切替は別の移行計画を要する。
- 共通部品は固定commit参照。全アプリへの強制自動更新や別オーナーへの署名鍵共有はしない。詳細は [権利・署名判断](WINDOWS_RIGHTS_AND_SIGNING_DECISION.md)。

## 独立した復旧経路（2026-12-11 追加必須要件）
[独立復旧・メンテナンス仕様](WINDOWS_INDEPENDENT_RECOVERY.md) を適用する。自動更新不能時でも本体非依存のSetupから更新、修復、同一版再導入、データ保護付きアンインストールを可能にする。初回専用Setupで既存導入を拒否するだけの構成は未完成。既存の信頼・署名・所有権・データ保護条件は維持する。
