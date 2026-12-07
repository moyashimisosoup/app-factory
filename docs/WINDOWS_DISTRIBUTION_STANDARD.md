# App Factory Windows Kit (AF-Windows) — 共通配布仕様 v0.1 提案

状態: 設計提案 / 未採用・未実装。2026-12-08 JST。App Factoryの共通基盤であり、新規アプリの申請・Repo作成・既存アプリの移行・契約・ライセンス変更・公開を承認するものではない。

## 1. 目的と適用範囲
Windowsデスクトップアプリの初回インストール、アプリ内更新、旧版保全、データ保護付きアンインストール、配布CI、署名を標準装備にする。新規Windowsアプリは採用後の初期化時に本基盤を候補として選択する。Web/PWAのみには適用しない。既存アプリは個別の互換性評価、データ保全、移行承認後に適用する。組織端末の管理ポリシーを優先し、権限昇格やセキュリティ制限の回避をしない。

## 2. 根拠・未検証事項
参照: [KOMU DESK PR #39](https://github.com/yama-books/komu-desk/pull/39)、HEAD db2b312eb5056baa1ea1fc65583cdc7f98d58547、[CI #47925674567](https://github.com/yama-books/komu-desk/actions/runs/47925674567)、[CHECKPOINT](https://github.com/yama-books/komu-desk/pull/39#issuecomment-7497120209)、[INSTALLER.md](https://github.com/yama-books/komu-desk/blob/db2b312eb5056baa1ea1fc65583cdc7f98d58547/docs/INSTALLER.md)。6ジョブ成功、Core各425、Inno 6での初回インストール・登録/リンク・危険パス/ジャンクション拒否・再インストール・架空データ保護付き削除・更新ZIP検証が確認されている。成果物は未署名Draft。非管理者の実端末、実配布版間のインストール後更新、実端末ネットワークは未検収。初回CIでpreview接尾辞付き数値版情報の不具合があり修正済み。共通基盤の完成を意味しない。

## 3. 基盤の構造
- 正本はApp Factoryに置く候補: docs/WINDOWS_DISTRIBUTION_STANDARD.md、templates/windows-desktop/、共通のpackage/verifyスクリプト、.github/workflows/windows-distribution.yml。既存コードをレビューして移植する。
- アプリ個別設定 distribution.json（schema_version、固定app_id/AppId GUID、publisher、表示名、entry_exe、architecture、version/channel、mutex、アイコン、インストール/データルートの相対識別子、署名モード、固定feed、build/smokeアダプター、互換性）。実データや秘密を含めない。パス、列挙値、名前を厳密検証しシェル式として評価しない。
- 共通の日本語Inno Setup雛形とパス防御・タスク・削除スクリプト。Innoの採用/商用ライセンスは審査ゲート。
- 安定した launcher と updater core（まず既存のKOMU方式を抽出評価、必要なら成熟OSSを利用）、アプリのライフサイクルアダプター（保存・終了可否・試験起動・データ互換性）、UIはアプリ内から呼ぶ。C#/.NET、Python等の個別実装は共通契約へ接続。汎用実行ファイル/ライブラリの選択はPoC後。
- 再利用Workflowは固定コミットSHAを参照、バージョン付き共通配布キットを提供。アプリ側で手動コピーによる分岐を増やさない。更新はレビュー済みPRで適用し、既存設定とデータを上書きしない。配布版App Factoryへの同梱はライセンス・権限確認後。

## 4. インストーラー規格
日本語を基本、英語も選択可能。オフライン自己完結を優先。既定 %LOCALAPPDATA%\\Programs\\<AppName>。専用の空フォルダーを選択可。管理者権限不要（PrivilegesRequired=lowest）、HKCUのアプリ登録、スタートメニュー必須、デスクトップ任意（初期ON候補）、ログオン自動起動任意（初期OFF）、完了時起動任意。固定GUID/登録先/ショートカット名をバージョン間維持。初回インストールと再インストールで設定を引継ぐが、ユーザーが外したショートカットはアプリ所有分だけ除去。現行アプリの更新同意は変更しない。
ローカル固定ドライブに限定し、ルート、システム、他のアプリ、データ、Temp、非専用フォルダー、UNC/ネットワーク、再解析ポイントやその祖先/子孫、非空の未知領域を拒否。再インストールは登録済み専用ルートのみ、未知/新しい版を上書きしない。移動は明示手順とバックアップ。Windowsパス正規化、長さ、大小文字、既存リンク所有権、書込可否、検査から操作までの競合を検証。実行中の強制終了はしない。

## 5. 更新・保全
初回Setup.exeとアプリ内更新ZIPは別成果物だが同じ検証済みビルド内容に由来する。既存のアセット名とfeed契約は移行前に維持。共通版はインストールルートの安定launcherから実行対象を選び、データルートと managed versions/cache を論理・物理分離。配置先を変えてもデータは固定識別子で管理。既存KOMUの元EXEからのredirectは互換アダプターとして扱う。
状態遷移: check → download → verify → stage → isolated smoke (架空データ、実データなし) → 明示適用 → 保存/正常終了 → 新版起動/ready handshake → active pointerを原子的切替 → 保全/監査。失敗、容量不足、通信断、キャンセル、プロセス残存、破損では旧版継続。旧版は直前の正常動作版を最低1版保持、初回アンカーも保全。新版の起動確認だけで長期の正常性を保証しない。データ移行はバックアップ、互換性検査、ロールバック可否を別途定義。不可逆な移行時に旧版を実データに接続させない。更新・アンインストール間のロック、競合、異常終了後の復旧、所有マニフェストでの旧版掃除を規定。未知のファイルは消さない。
更新チェックはネット接続方針をアプリごとに承認、既定OFFを基本。手動確認可、更新適用は既定明示承認。進捗はダウンロード量と検証/展開/起動を区別。HTTPS許可先・固定app_id/channel/arch/version、上限、ZIP traversal/リンク/重複拒否、配布元digest、期待する署名者、署名付きマニフェストまたは成熟した署名付きfeedを検証し、ダウングレードとチャンネル乗換えは明示許可以外拒否。同一配布元SHA256は真正性の代替ではない。未署名は開発用限定。署名済みチャネルへの移行時は無署名フォールバック禁止。署名鍵変更/失効手順を別途設計。

## 6. アンインストール
既定ではインストーラー所有のファイル、ショートカット、自動起動、HKCU登録のみ削除。データ、設定、履歴、認証関連、バックアップ、旧版は保全。アプリの管理対象を検証できる場合だけ、明示承認を得て管理版を掃除する別工程。アンインストール後の更新版孤児は記録し、再インストールに備える。全削除機能は別操作/別承認、バックアップ/プレビューを伴う。再帰的にユーザーデータや未所有ファイルを削除しない。削除後は再インストールして既存データを読めることを試験する。

## 7. CI / リリース契約
app build/test → clean package & SBOM/依存一覧 → unsigned preview or authorized signing → verify signatures → installer & update ZIP → checksums/署名付きmanifest → Windows lifecycle tests → draft release → owner approval → publish/readback。署名でバイトが変わるためハッシュは最終成果物から生成。Setupと更新ZIPは別チェックサム、同じソースSHA/バージョン。数値Windows version metadataと人間向けpreview版文字列は分離。artifact size/digest/版/コミット/CIを照合。公開と署名を別ゲート。署名・リリース資格情報をfork PRや非信頼ブランチに渡さない。Workflowは最小権限、固定SHA、署名は保護environment/本人承認、必要ならOIDC、アプリ別認可・監査。
必須試験: 初回/カスタム配置、日本語/空白/Unicodeパス、既存未知フォルダー/データ領域/ルート/ジャンクション拒否、HKCU/リンク/自動起動選択・解除、通常ユーザーの権限確認、再インストール/上書き禁止、起動、実際のA→B更新とB→A復帰、壊れたZIP/署名/ハッシュ/別アプリ/別arch/チャンネル/ダウングレード/通信断/容量不足/キャンセル、更新と削除競合、データスキーマ、削除/再インストールと架空データ・無関係ファイルのcanaryハッシュ保持。CIは合成データのみ、実端末/組織規則は別受入。Hosted runnerが管理権限を持つ場合に通常ユーザー実行の証明としない。
PrivateアプリのCI、artifact、update feedは権限のあるPrivate環境に限定。GitHub Private Releasesを無認証公開feedとして扱わない。PATを配布バイナリに埋め込まず、個人用認証/承認済み社内配布/オフライン手動更新を選択。必要に応じ自宅self-hosted runnerを信頼済みworkflow専用に使い、public fork PRを実行させない。公開するのは利用者が明示承認した成果物のみ。

## 8. コード署名
Authenticodeと更新パッケージの独立署名を区別。app-owned EXE/DLL/launcher/updater→setup/uninstallerを署名、第三者バイナリの署名は保持し無断再署名しない。タイムスタンプ、期待するpublisher/信頼チェーン、失効、鍵更新を検証。秘密鍵をrepo/CI artifact/配布物に格納しない。個人開発者の署名を他の配布利用者へ共有しない。
- OSS: SignPath FoundationはOSIライセンス・公開ソース・公開済み/保守・審査・署名承認等の条件。Public Repoだけでは適格ではない。各アプリ審査。
- Private: 公開信頼の商用クラウド署名/CA証明書を比較。Azure Artifact Signingは公式のBasic $9.99/月・5,000署名（2026-12-08確認）、日本法人等はPublic Trust対象だが個人は米国・カナダ限定。日本の個人では契約可能な別CA/サービス要調査。Private Trust/自己署名は管理された端末の信頼配布が必要で一般配布の警告解消に相当しない。自己署名は隔離CI用途。SmartScreen警告の消滅は保証しない。
- Inno Setupの商用利用について作者がライセンス購入を求めている。利用区分・CI同時実行条件・現行利用の権利を確認し、契約は別承認。代替候補 WiX/MSI等は個別に評価。
- WinSparkleは署名付きappcast等を利用できる候補、VelopackのWindows Setup.exeはone-clickで標準の配置先選択ウィザードとは要件が異なる。既存OSSを評価してから共通エンジンを決定。
- provider adapter: unsigned-dev / oss-approved / private-public-trust / managed-private-trust。各app_idとリポジトリ、署名対象、承認者、対象チャネルを許可リストに束縛。契約やライセンス変更は本人の別途承認。正式署名の成功がない場合は署名必須チャネルへの公開を止める。

## 9. 段階導入
M0: KOMU DESK PR #39の通常ユーザー・実更新・削除の実地検収と仕様レビュー。
M1: app_id/パス等を設定化、汎用インストーラーと架空サンプルのCI（契約/licence条件確認）。実データなし。
M2: 共通launcher/update契約と既存アプリ接続PoC（.NETとPython各1、個別承認）。互換性とA→B→Aを検証。
M3: 公開/非公開feed分離、共通CIと成果物契約、署名providerの無署名/テストモード。
M4: 本人が署名方式・ライセンス・実運用条件を承認後に実署名検証。
M5: App Factory初期化のWindowsプロファイル、配布版への反映（別承認）、既存アプリは個別移行。採用済み仕様への変更はPRとCIで管理。
現状はM0の資料照合のみ。新規リポジトリ・基盤実装・既存アプリ変更・ライセンス変更・契約・実機検証は未実施。

## 公式参照
- https://jrsoftware.org/inno-setup/purchase
- https://jrsoftware.org/inno-setup/purchase/terms
- https://jrsoftware.org/inno-setup/documentation/topic_setup_signtool.htm
- https://learn.microsoft.com/windows/apps/package-and-deploy/smartscreen-reputation
- https://learn.microsoft.com/en-us/azure/artifact-signing/quickstart
- https://learn.microsoft.com/azure/artifact-signing/how-to-change-sku
- https://signpath.org/terms.html
- https://winsparkle.org/guides/getting-started/
- https://docs.velopack.io/packaging/installer
- https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows
