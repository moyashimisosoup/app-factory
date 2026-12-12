# App Factory Agent Instructions

本リポジトリは **Public**。Issue、コメント、Actionsログ、PR差分は一般公開される。APIトークン、個人情報、学校の情報、チャットURL、非公開アプリの詳細、Private RepoのURLや内容を投稿しない。

## 受付と権限

- 「新アプリ案：」は構想相談のみ。勝手にIssue・Repoを作成しない。
- 「採用してApp Factoryへ申請」と本人が明示した場合だけ、**公開して問題のない一般的な情報**でIssueを作る。Private申請はpublic_intake_ack=true・schema_version=2・visibility=privateを必須とする。Public申請はschema_version=3・visibility=public・public_repo_ack=trueを追加し、明示的な公開承認がある場合のみ受理する。機密性があれば公開Issueに投稿せず非公開の代替管理を提案。
- GitHubに同種/同名RepoやSession Deck台帳登録がないか、申請前に現在情報を照合。
- **Repo作成には追加の本人承認**が必要。対象Issue番号を再確認し、承認を得た時のみfactory-approvedラベルを追加する。
- Issueに承認ラベルを付ける前に、必要なActions Secret APP_FACTORY_REPO_CREATORの登録があると決めつけない。未確認なら未確認と伝える。
- 生成先Repoの可視性はPrivateを初期値とする。Public作成はユーザーが対象RepoとPublic可視性を明示承認した場合だけ、v3申請を用いて許可する。削除・Archive、Pages公開、別オーナー作成は個別の明示承認なしに行わない。

## 完了基準

1. 公開Issueが作成できたことと、Private Repoが生成されたことを区別。
2. Actions成功、生成先の存在と申請されたPrivate/Public可視性の再確認が取れた場合のみ「Repo作成済み」と報告。
3. 初期ファイルのcommit/読戻し、APP-IDを台帳へ登録・読戻し、Pages公開、実機検収は**別々のマイルストーン**。
4. Secretの値はChatGPTへ送らせず、GitHub Actions Secretにのみ登録するよう案内。資格情報の存在を確認できない場合は未確認と記録。
5. 同一Issueの承認slugを変更・再作成しない。処理失敗時はGitHubの実行ログを確認し、非公開RepoのURLや秘密の漏洩を避けて原因を報告。
6. 本番用コードを変更するときは小さなPR＋CI検証＋main読戻しを優先する。

## 初期化と運用保護

- mainへの変更はPR・CI成功を原則とし、GitHubのブランチRuleset適用状況を別途確認する。設定案だけで「保護済み」と報告しない。[設定手順](docs/BRANCH_PROTECTION.md)。
- Actions失敗時は実Repoの有無・可視性を先に照合し、同一Issueのラベルを勝手に付け直さない。[復旧手順](docs/INCIDENT_RUNBOOK.md)。
- GitHub Actions Secretに保存するPATの実際の期限はGitHub画面で確認し、期限前更新は所有者が行う。Secretの値は取得・表示しない。
- Repo生成後のスターターは[初期化手順](docs/REPO_INITIALIZATION.md)に従い、テンプレートを必要な場合だけ使う。作成専用PATを既存Repoの内容編集に使わない。
- 新規WebアプリのPages公開は承認後に [GitHub Actions標準公開手順](docs/PAGES_ACTIONS_DEFAULT.md) を適用し、Source=GitHub Actionsの設定読戻し・実デプロイ・URL確認を区別する。未承認の公開や既存方式の無断変更はしない。作成専用PATの権限は拡大しない。
- Session Deckの台帳は最新情報と公開可否を照合してから更新。試験用Repoを新アプリとして二重登録しない。

運用の正本は [README.md](README.md)。初期歴史資料は [Session Deck](https://github.com/moyashimisosoup/session-deck/blob/main/docs/APP_FACTORY_LAUNCH_PLAN.md)。

## 対象オーナーの拡張（v4）

- v2/v3申請は引き続き`moyashimisosoup`専用。v4申請だけ、明示した`target_owner=yama-books`を許可する。任意の第三者所有者への作成は不可。
- 各オーナーの作成権限は別Actions Secretに分離する。環境変数 `APP_FACTORY_YAMA_BOOKS_REPO_CREATOR` の実在・有効性は確認なしに断言しない。
- Scriptは認証ユーザーIDと申請先を照合し、既存名衝突・owner・可視性・Issue紐付けを確認する。承認ロックにownerを含めて変更を防ぐ。
- 新しい対象Issue・作成先・Public可視性を再確認し、**Repo作成に対する別途の明示承認**を得てから`factory-approved`を付与する。

## Windowsデスクトップ共通配布（評価キット）
- Windowsデスクトップアプリは初期設計に日本語per-user Setup、アプリ内更新、旧版保全、データ保護付き削除、配布CIを必須タスクとして記載する。Web/PWAのみは対象外。portable等の例外は理由と本人承認を記録。
- [共通仕様](docs/WINDOWS_DISTRIBUTION_STANDARD.md)、[導入・検収](docs/WINDOWS_KIT_ACCEPTANCE.md)、[adapter契約](docs/WINDOWS_ADAPTER_CONTRACT.md)を参照し、評価キットを不変commitで固定する。評価候補は正式配布の承認ではない。既存アプリの固定GUID・データ・更新形式を無断変更しない。
- 署名サービス契約・ライセンス変更・実アプリ移行・正式公開は別承認。Private成果物を公開側CIへ送らない。署名済みチャネルの未署名fallbackを禁止。実地検証前に実用完成としない。

- Windows評価版の導入入口は [WINDOWS_KIT_START_HERE.md](docs/WINDOWS_KIT_START_HERE.md)。新規・既存・Private・Basicの手順を分離し、[権利と署名の承認前判断表](docs/WINDOWS_RIGHTS_AND_SIGNING_DECISION.md)を参照。評価CIと実機/正式配布の完了を区別する。

- 自作AF-WindowsのMIT適用範囲は [WINDOWS_LICENSE_SCOPE.md](docs/WINDOWS_LICENSE_SCOPE.md)、全文は [LICENSES/AF-WINDOWS-MIT.txt](LICENSES/AF-WINDOWS-MIT.txt)。対象外のFactory本体・個別アプリ・外部コードに適用しない。新規ファイル・外部素材は権利確認の上で範囲を更新し、再配布時はMIT全文・第三者通知を保持。

- 新規Windowsアプリは [標準配布ビルド入口](docs/WINDOWS_NEW_APP_BUILD.md) を初期設計・ロードマップに含める。本体/Setup一括署名は評価経路から開始し、正式provider・実機・権利ゲートを別途満たす。Web/PWAには要求しない。

## 共通技術資産の選択・還元
新規・既存アプリの共通機能は [資産カタログ](docs/TECH_ASSETS.md) を先に照合する。各正本を維持、固定版と権利・用途・成熟段階・検証証拠で採用を判断。Experimentalは正式推奨しない。既存部品の改良を優先し、不要な新Repo/重複実装/台帳更新を避ける。Cloudflareは明示選択のPreview（Coreと模擬評価のみ）、Sync/Authは独立候補。実環境・権限・有料契約は別承認。

- Windows配布は [独立した復旧経路](docs/WINDOWS_INDEPENDENT_RECOVERY.md) を必須とする。本体の自動更新・起動が不能でも外部Setupから更新・修復・再導入・データ保護付きアンインストールが可能であることを個別アプリで検収する。OS登録とオフライン復旧手段を含め、初回導入専用Setupだけを配布完成としない。

## Cloudflare Kit（選択式・評価）
- 静的WebはGitHub Pages標準を維持。Cloudflare Kitは所有者管理下で明示選択するPreview評価資産。APP-038 runtime/固定lockとKit CI成功を根拠とする。実アプリのstaging導入はPilotの別検収。Auth/Sync/Storage/Schedulerは参照・契約のみ。既存アプリへ選択を強制しない。Museは読み取り監査、GitHub Actionsが実行主体。無料評価のbuild/dry-runだけを先行し、実staging/本番・リソース作成/削除・権限拡大・課金・既存Wrangler移行は別承認。Factory作成専用PATは変更しない。Basicへの複製は別の権利確認・固定commit同期。
