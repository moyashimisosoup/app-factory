# App Factory: 新アプリRepo初期化の標準手順

**非ローカル・Web優先。** 新Repo生成の次に実施する半自動の手順。初期ファイルを自動投入する権限をApp Factoryの作成専用PATに追加しない。

## 初期化前の必須確認

- 既存Repoと全体台帳を照合。作成元Issue、Repo owner/slug、申請可視性、作成Run、実在するRepoのdefault branchを確認する。
- 新Repoに書込み可能な**GitHub接続**を確認。書込み不可ならセットアップを止め、接続権限の調整を依頼する。
- Publicで作成しても、秘密情報・学校情報・セッション固有情報を含むファイルは追加しない。
- 採用アプリのWeb試作が適切か判断し、Web以外ならindex.htmlを無理に用意せず個別の設計を優先する。

## 最小Webスターター

テンプレート正本は [templates/web-minimal](../templates/web-minimal/)。パスと責務:

| 配置先 | 内容 |
| --- | --- |
| README.md | アプリ名、目的、試作の状態、動作方法 |
| AGENTS.md | このRepoでの開発・安全・引継ぎルール |
| index.html | 依存なしのレスポンシブ静的Web試作 |
| docs/ROADMAP.md | 構想から検証までの小さな段階表 |

- 各テンプレートのプレースホルダーを実案件の公開可能な値で置換。HTMLはエスケープする。
- 既存READMEがGitHubで自動生成されているので、**読戻しと差分確認後に更新**する。初期化により説明を失うことを避ける。
- その他のファイルは必要になるまで追加しない。CI、PRフロー、APIの導入はアプリごとに判断する。Pagesを選び公開承認を得た場合は [GitHub Actions標準公開手順](PAGES_ACTIONS_DEFAULT.md) に従い、Source=GitHub Actionsを設定して読戻す。
- GitHub上で作成・更新し、コミットSHAとファイルの読戻しを確認する。未検証のブラウザ挙動を「動作確認済み」と書かない。

補助スクリプト: scripts/render_starter.py は4ファイルを**新しい出力フォルダ**へ安全に生成する任意のオフライン補助。公開承認済みPublic Web案件は --pages-approved で標準Pages workflowも生成する。生成先Repoへ書き込まない。既存フォルダは上書きしない。ChatGPTのGitHubツールで作業する場合はテンプレートを直接参照すればよく、ローカルPythonのセットアップは不要。

## Session Deck連携

1. [Session Deck 全体台帳](https://github.com/moyashimisosoup/session-deck/blob/main/docs/APP_PORTFOLIO.md)の最新を取得し、ID重複、既存Repo・名称重複、公開可能な情報を照合。
2. APP-IDは**台帳へ正式登録した時に確定**。仮番号を創作しない。試験用Repoなら新規APP-IDを付けず、App Factoryの検証記録にとどめる。
3. Publicな台帳にはPublic RepoのURL、またはPrivate案件の場合は非機密の一般的概要と確認結果だけを記載。Private RepoのURL、Issueの非公開内容や秘密情報は掲載しない。
4. 確認日/JST、現在の段階、完了証拠（コミット・Actions）、未実施、次の1操作を書込み、**GitHub読戻し**する。
5. 各アプリのREADME、AGENTS.md、詳細仕様はそのRepoで管理。Session Deckに同じ仕様を重複複製しない。

## 完了報告の区別

- [ ] 作成Run成功
- [ ] リポジトリ存在と可視性の再確認
- [ ] 初期ファイルのcommitと読戻し
- [ ] 台帳登録と読戻し（正式な採用アプリのみ）
- [ ] CI（導入した場合）
- [ ] Web公開（別の明示承認）
- [ ] ブラウザ／スマホ実機検証（別途）

すべてを同時に完了扱いしない。

## Windowsデスクトップ初期化（評価キット・標準開発タスク）

[Windows Kit START HERE](WINDOWS_KIT_START_HERE.md) を最初に参照。初回Setup、アプリ内更新、旧版保全、データ保護付き削除、配布CIをロードマップへ含める。Web/PWAのみは対象外。例外は理由と本人承認を記録。既存アプリはGUID、パス、更新契約を維持。

新規アプリの設定・検収生成は [検収レコード](WINDOWS_ADOPTION_EVIDENCE.md) を参照。固定kit commit、固定app commit、架空データのみで評価。生成器は新規ディレクトリにだけ書き込む。正式導入・コード複製・署名・公開には権利確認と各承認が必要。Repo生成用PATの権限は変更しない。

新規Windowsでは [標準配布ビルド入口](WINDOWS_NEW_APP_BUILD.md) を初期設計に取り込み、本体/署名/Setup/更新のタスクを必須にする。ローカル評価と正式公開の条件を混同しない。

## Cloudflare Kit（必要時のみ）
静的Webは既存Pagesスターター。API/認証/同期/DB等の必要がある場合は既存選択肢と比較。[Cloudflare Kit](../kits/cloudflare/README.md) は所有者管理下で明示選択するPreview評価資産。固定lockと認証情報なしCIで評価し、自動導入・実環境検収済みとは扱わない。Auth/Sync/Storage/Schedulerは参照・契約段階。Basic同期・他Repoへの組込みは権利と承認を別途確認する。新規APP-IDを創作せず台帳照合。秘密なしCIを先行、既存staging適用・本番変更・課金・リソース作成削除は別承認。既存Wranglerは継続可。
