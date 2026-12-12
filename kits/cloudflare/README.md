# Cloudflare Kit 0.1 — Preview / 明示選択の隔離評価

正本は app-factory/kits/cloudflare。所有者管理下で明示選択するPreview評価用テンプレートであり、正式配布・自動導入・実環境検収済みではない。最新の採用判定は末尾の2026-12-12記録を参照。Windows Kit・web-minimalを置換しない。Basicは初期案内で参照し、権利レビューと固定commitによる同期が承認されるまではコピーしない。静的WebはPages標準。認証・同期・API・DB・定期処理の明確な必要がある時のみ追加。新規repo、Cloudflare資源、APP-IDを勝手に作らない。

## モジュール
| モジュール | v0.1実装 | 選択基準 |
|---|---|---|
| Core | cf 1.0.0 / Wrangler 4.173.1 / Node 24.22.3 固定、読み取りhealth、設定renderer・両mode dry-run | APIが必要 |
| Auth | Cloudflareから独立する共通認証部品の参照候補。APP-038で評価中、ここでは実装しない | 個人データ/認証 |
| Database | D1の架空binding、初期SQL、SQLite migration/CAS/backup mock | 永続データ |
| Sync | 独立Sync Kitの参照候補。APP-038の既存protocol/IndexedDB/CAS/再送/競合実装を評価後抽出。ここでは実装しない | 端末間同期 |
| Storage | 権利/容量/アクセス契約のみ。R2未有効化 | 大容量blob |
| Scheduler | UTC・重複実行・冪等契約のみ。Cron未有効化 | 定期処理 |
| Monitor | 80%/100%閾値のpure function、監査契約 | 使用量・障害の可視化 |

```sh
python kits/cloudflare/scripts/render.py kits/cloudflare/profile.example.json NEW_DIRECTORY
cd NEW_DIRECTORY
npm test
python tests/database_test.py
npm ci --ignore-scripts --no-audit --no-fund
npm audit
npm ci --no-audit --no-fund
./node_modules/.bin/cf build --mode staging
./node_modules/.bin/cf deploy --prebuilt --dry-run --no-provision
./node_modules/.bin/cf build --mode production
./node_modules/.bin/cf deploy --prebuilt --dry-run --no-provision
```

APP-000は架空fixture専用、実台帳に登録しない。出力先新規のみ。評価configは実account ID・remote_deploy=true・有料planを拒否。staging/productionのWorker名、架空D1 IDを別にする。Workers.dev・preview URL・Cron・外部ルートは未有効化。Core単独も生成可。Auth/Syncを選択しても参照文書だけが生成される。固定lockはAPP-038の監査済み依存142項目と一致（root metadataのみKit用に変更）。互換性日付2026-11-23、Node 24.22.3で再現済み。認証情報を持たない隔離環境でのみコマンドを実行。audit失敗時は停止。Core-onlyの場合はDatabaseテストを省略。初回CI 48746829430以降の歴史的証拠は下に保持。cfの自動更新・--temporary-accountは禁止。

## 権限・実デプロイ（今回未実施）
MuseはMetadata Read-Onlyを原則。Content Read-Onlyは個別承認時だけ。cf cli search / help / schema / dry-runを先に使い、GETの結果は秘密・ID・ログ中の個人情報を除いて返す。実際の変更は行わない。既存OAuth権限を勝手に広げない。
GitHub ActionsはPRのbuild/test/dry-runに秘密を渡さない。実デプロイは別PRで対象アプリ専用の環境 cf-staging / cf-production、既存Worker単位の新Editorを優先（下記の権限検収が前提）、環境別トークン/DB/Storage、デフォルトbranch限定、承認済みcommit、concurrency、権限と対象ID readbackを検証。実トークンはGitHub環境Secretのみ。実際に環境保護が使えるか（Private/プラン差含む）確認。不可能なら手動承認経路を保持し自動デプロイ停止。デプロイworkflow候補は追補により削除した。実account設定・実既存Worker照合・lock・承認gate・stagingテストを別PRで実装・レビュー後のみ導入。cf deploy --no-provision はbinding自動作成を防ぐがWorkerそのものの存在確認の代替ではない。新Individual Workers EditorはWorker作成/削除不可。従来Workers Scripts Editや製品全体のEditorへの自動fallbackは禁止。--force禁止、設定・トラフィック分割の変更は別承認。本番はstaging受入後に別承認。CI/稼働はMuse不要。

## D1
SQLは順序固定・追加型、既存migration改変禁止。ローカルSQLite模擬を先行、D1実際のローカル環境は cf d1 migrations apply <reviewed-local-db-id> --local --dir ./migrations のように明示。cfは省略時にremoteを対象にするので注意。実stagingと本番DB ID照合・適用前bookmark/バックアップ・復元手順・行数/整合性確認・失敗時停止を別検収。FreeのTime Travelは7日、長期backupは別の承認済み非公開保存先へ暗号化して扱う。復旧は別承認、他アプリDBや本番の削除なし。

## Auth / Sync / Storage / Scheduler
実AuthではOIDC等の確立した認証providerの署名/issuer/audience/期限/失効検査、CSRF・CORS許可origin・セッション管理を選定。client user IDは信用しない。Syncはサーバーprincipalを所有者キー、CASとoperation receiptを同一atomic transaction、同一operation ID・異なるhashは拒否、競合409と差分再取得、tombstone保持、端末失効・暗号化・監査ログ最小化。APP-038の既存実装を正本とし、契約の共通抽出は実証後。Cloudflare固有adapterとSync/Authの純粋ロジックを分離。Storage/Schedulerは選択時に個別のquotaと権利をレビューし、実装するまでbinding/triggerなし。R2は未有効化、課金可能なsubscriptionとして別承認。

## 無料枠・監視
Workers Free 100,000 requests/day、10ms CPU/invocation（公式2026-12-11照合）。D1 Freeは行読書込・保存量に日次等の制限、超過で失敗する。共有アカウントの予算とstagingを分離して考える。Workers spend limitは全Worker共有、請求の厳密上限ではなく他製品料金対象外、遅延やサブスクリプション料もある。無料枠の存在だけで課金リスクなしと判断しない。Workers Freeを維持、R2未有効化、Paid限定機能を使用しない。無料上限で停止するリスクとアカウント共有枠の競合を明示。R2は無料枠を超えると課金されるため有効化・支払方法登録禁止。週次usage監査は取得可能範囲のみ、欠測を0と扱わない。警告80%、上限100%はKitの暫定方針。実測・アラート・停止設計は未接続。障害は公式statusとhealth/CIを調べ、同一障害で無限再試行しない。

## Muse / Session Deck 対応
非公開台帳に APP-ID、repo、kit commit、staging/prodのWorker/D1等の実ID、plan、所有者、最終監査時刻、権限範囲・usage・CI/health証跡、未検収/次の操作を記録する。Secret値、private URL、学校データを公開Repoに置かない。公開台帳は一般概要と公開可能な参照だけ。Museはread-only observationを提供、Session Deckが正本の対応を保持し、アプリ自体は依存しない。今回は架空profileのみ、実台帳/環境に未接続。

## Wrangler段階移行
既存Wranglerは継続使用。cf API監査と並行可能。対象repo/HEAD・lock・Worker/DB/ルート/秘密名・環境を読み取り監査。専用branchで cf migrate --dry-run を実行。承認後だけ実migration、TODO解決、旧config維持、local/staging build/dry-run比較、既存staging実検収、prod別承認。--force禁止。rollbackは従来config/lock/approved Worker versionを保持し、DB変更は別rollback計画。

公式資料: https://developers.cloudflare.com/cf/ 、https://developers.cloudflare.com/cf/agents/ 、https://developers.cloudflare.com/cf/ci/ 、https://developers.cloudflare.com/cf/projects/ 、https://developers.cloudflare.com/cf/wrangler/migrate/ 、https://developers.cloudflare.com/workers/authorization/ 、https://developers.cloudflare.com/workers/platform/pricing/ 、https://developers.cloudflare.com/workers/platform/spend-management/ 、https://developers.cloudflare.com/d1/reference/time-travel/ 、https://developers.cloudflare.com/d1/reference/migrations/ 。

## 評価の引継ぎ（2026-12-11・歴史記録）
- [APP-038 PR #27](https://github.com/moyashimisosoup/time-estimate-checker/pull/27) HEAD `a2e02336502e77fa200066b0190d6c5740662ad9` はDraft。CI [48717427769](https://github.com/moyashimisosoup/time-estimate-checker/actions/runs/48717427769) は導入/build/dry-runとlocal Worker起動まで成功、`/__evaluation` HTTP 500 `invalid public key` で失敗。lock候補artifactあり、未コミット。既存APP-038の同期protocol、JWT、実DB評価を二重実装しない。APP-038担当セッションが修正・評価を続ける。
- Museの読取専用実アカウント監査、CLI検索/schema/dry-runの成功は本人からの報告として記録。APP-007の対応付けは監査事例でruntime実証に数えない。実account/DB ID・ログは非公開管理先に保持。
- [Factory初回評価CI 48746829430](https://github.com/moyashimisosoup/app-factory/actions/runs/48746829430) は架空両mode build/dry-run成功。追補前の試験は消さないが、APP-038のJWT/プロトコル成功やlock再現性の代替ではない。今回のPRをExperimental Draftとして保持し、正式採用・Basic同期・staging適用を保留。

## 並行開発時の確認（2026-12-11）
共通資産カタログの [CF / SYNC / AUTH](../../docs/TECH_ASSETS.md) を正本索引とし、別Kitの再実装・二重登録をしない。Core必須＋6選択機能の全64組合せを生成試験（有効40、無効24）。Core単独とDB/Monitor付き既定例を実行。認証情報・Cloudflare contextの環境変数を検出したら模擬CIを試験前に停止（値は出力しない）。これはhosted CIの防御であり、手元の保存済みOAuth loginや別CLI経由の実行を完全に封じるsandboxではない。評価用profileの remote_deploy=false は設定契約であり、Cloudflare側の書込拒否を保証するものではない。実CLI再検証はAPP-038のレビュー済みlock後、独立したcredentialなしの環境でのみ行う。実デプロイ用workflowの追加は昇格後の別承認。公式CI文書の build→prebuilt dry-run→同一prebuilt deploy の順序を踏襲し、staging/prodの独立した出力・承認・tokenを使う。正式採用前の反復CLI評価は行わない。

## Muse追加監査の反映（2026-12-11）
- APP-038のworkerd実測：node:crypto JWK exportが未使用/private fieldをundefined付きで返す問題とES256 dsaEncoding非対応。合成JWKSを公開パラメータに整形し、共有JWTの署名検証のみWebCrypto候補へ変更。秘密鍵混入・弱RSA・issuer/audience/期限等の検査は維持。APP-038 Draft #27でNodeと実workerdを検証、ここにAuthを複製しない。
- 権限の重要な相違：Museは旧Workers Scripts Editのaccount scopeを確認した。公式2026-11-25更新の https://developers.cloudflare.com/workers/authorization/workers/ と https://developers.cloudflare.com/workers/authorization/ は新Individual Workers EditorをAPI tokenにも提供し、既存Workerへのdeploy可、作成/削除不可と明記。旧権限と新resource scopeを区別する。実アカウントでの提供状況、account-owned token作成画面、cf CLI互換性は未確認。Museにread-only再照合依頼。利用できなければ自動デプロイは停止し、広域権限やアカウント分割へ勝手に移行しない。既存bindingへのdeployのみなら別D1/KV/R2書込権限不要（直接migration等は別承認）。
- GitHub公式 https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments ：publicは現行プランでEnvironment保護利用可、PrivateはFree/Pro/Teamでrequired reviewers等に制約あり。個別repoの実設定/planは未確認。無料方針を維持し、必要な保護を実現できなければ自動本番deployなし。
- D1 Free Time Travel 7日（Paid 30日）、復元上限10回/10分/DB。長期backupは別承認の非公開保存先。SQL exportは実行中DBをblockするため本番実行前に影響確認。公式 https://developers.cloudflare.com/d1/reference/time-travel/ 、https://developers.cloudflare.com/d1/best-practices/import-export-data/ 、https://developers.cloudflare.com/d1/platform/limits/ 。R2課金条件は https://developers.cloudflare.com/r2/pricing/ を使用し、未有効化を維持。
- cfとWranglerのどちらが設定/配備正本かをアプリ別に記録し、交互deployしない。self-update/--force/--temporary-account禁止。schema確認、lock更新と互換性日付更新は同じレビューPR。Node/cf/Wranglerの候補pinは変更しない。
- 公開台帳はAPP-ID/Kit版/成熟段階等の一般情報、非公開対応表は実ID/CI run/Worker version/plan/監査時刻/次の操作。Muse既存registryを原型とし新管理基盤なし。L0監査の範囲で取得可能な情報のみ、ログ/Analytics権限追加は別承認。実データ・秘密値は保存しない。
- Preview条件：APP-038 Node/実workerdのRS256+ES256+protocol成功、lock review/commit/npm ci再現、Kit CI、依存ライセンス/install scripts確認、無料運用条件確定。実stagingはPilotの別承認。現在Experimental/Draft維持。課金/実権限/実リソース変更なし。

## Muse最終確認監査（2026-12-11 21:00 JST）
- APP-038 #27 HEAD 9bf96cac77b633397d0ba92ecae5551c75c6723d の実workerd 12項目・Node・M1・PostgreSQL CI成功を双方で照合。JWTの秘密鍵フィールド混入検査は維持。現在はDraft評価でありmain/実provider/実D1の検収ではない。
- 新Individual Worker Editorのaccount-owned API token対応、既存Workerの更新・rollback・secret操作と作成/削除不可、旧Workers Scripts Editのproduct scopeを双方確認。既存bindingの配備とD1直接migration権限は別。Routes/Custom Domainsはzone追加権限等が必要で、今回対象外。Muse L0 tokenのpermission_groups GETは403、現accountでの選択肢とcf実互換性は未確認。Pilot時に別承認の既存staging 1件で検証し、広域権限へのfallbackなし。Dashboardで選択肢の有無を確認するだけならtoken作成不要。
- 正本はAPP-038 run 48759069833 artifact 16507108924。ZIP SHA256 e342b63fea746ee2f8e24e4f5a5e54fe4e47d18ae1d5589751961ed62f532147、package-lock.json SHA256 c9aee9fc73cd70473cd297d2a91c5c29da511b08421c62569d33044844a4372d。添付実バイト再照合一致。109依存、ライセンス MIT61/Apache-2.0 26/MIT OR Apache-2.0 5/LGPL含む14/CC0 1/ISC 1/0BSD 1。install script 4（esbuild、workerd×2、macOS optional fsevents）。Muse再解決物のhashは異なるので採用しない。
- テンプレートは package.json / reviewed lock / 自作コードのみ、node_modules・依存バイナリ・offline archiveを同梱しない。sharp/libvips LGPL関連がビルドツール依存であることは実bundle検査と別。再配布時は当該ライセンス/NOTICE/ソース入手義務を個別に確認。メタデータとMuseのscript予備監査は実配布の権利保証ではない。npm auditはMuse側でendpoint遮断、APP-038 CIで固定lockを対象に実行する。監査不能は0件と扱わない。
- Workers Free維持、R2未有効化、Paid機能なし。Free上限停止・共有枯渇を監視、非公開週次監査・公開台帳の一般情報のみ。追加権限/実トークン/課金/実環境変更なし。Previewは固定lockコミット後の再現性、権利・install scripts・脆弱性確認、Kit生成物CIを条件とする。Pilotの実デプロイは別。

### 固定lock監査の結果：Security HOLD
APP-038 PR #27 commit 7204b136ee718b8a77685e89164f528e0216c738 に実バイト一致の旧候補lockを保存し、生成fallbackを除去した。npm ci --ignore-scripts成功、Linuxでの実lifecycle manifest確認済み。npm audit実行可能、High 3件（ws GHSA-37g9-w4hg-h9qr 1件とminiflare/wranglerへの波及）、Critical 0件。run 48779195479、コミット後再CI 48779727071 はaudit gateで停止、M1/PostgreSQL回帰成功。CI失敗は正しいセキュリティ停止であり、修正済みとは扱わない。旧候補は履歴・再現証跡のみ、Kitへ同期禁止。audit提案のWrangler 4.173.1を最小限の別候補として検討する（cf側依存との互換・lock差分・license/install script・audit・実runtime再検収必須）。cf self-update、npm audit fix --force、audit除外による通過は禁止。Preview保留。依存監査・実環境への書込・課金・権限変更の境界は維持。

## Security update candidate (2026-12-12)
Muse's follow-up and APP-038 run 48943630320 agree: Wrangler 4.173.1, cf 1.0.0, Node 24.22.3, miniflare 5.20261208.1, workerd 1.20261208.1 and ws 8.23.1; dependency entries 142, npm audit 0 at test time, actual runtime 12 checks. Candidate fixed at APP-038 commit b239ccf3b29c1b96967e52e07246824c1eb7d3b1, lock SHA256 c06fa7a529d2c9d8b2212ae44782a185b96584d726045c1738412860b4f1f05b. Kit lock derived from that exact source by changing only root project name/version metadata, no dependency re-resolution; all 142 dependency objects preserved. Core emits lock, CI checks byte equality, npm ci --ignore-scripts, audit, normal npm ci and both mode build/prebuilt dry-run --no-provision for default and Core-only. Compatibility date unchanged. No node_modules distributed. Actual fixed APP-038 CI and Kit CI, source rights and adoption judgment remain required. Experimental draft; no live deployment workflow.

## 現行採用判定（2026-12-12）
**Preview — 所有者管理下の明示選択・認証情報なし評価に限る。** 上記のExperimental/HOLDは当時の履歴。採用判定はこの節を優先する。APP-038 #27固定commit `b239ccf3b29c1b96967e52e07246824c1eb7d3b1` は [CI 48943819580](https://github.com/moyashimisosoup/time-estimate-checker/actions/runs/48943819580) 成功（audit全重大度0、Node16項目、workerd12項目、M1/PostgreSQL/Supabase回帰成功）。Kit検証commit `c6f4fbf38159031b5f475c78b94868588311f200` は [専用CI 48943928917](https://github.com/moyashimisosoup/app-factory/actions/runs/48943928917) と [全体CI 48943928897](https://github.com/moyashimisosoup/app-factory/actions/runs/48943928897) 全成功。Core/既定構成×staging/productionの4 dry-run、64選択組合せ、SQLite/Monitor模擬。Kit lock blob `390f692cde932896c9ea561a8374b0870cde3f16` とAPP-038 lock blob `e6bb97ba2077575ff5ae75f6602c8b553edaa8d5` の非root依存142オブジェクトを直接照合し一致。旧lockは履歴のみ。初回の候補検査で@types/wsをwsと誤計数した失敗は修正済み、同一候補hashを再確認。将来のaudit結果は保証しない。

### 権利と利用範囲
Museの依存メタデータ/標準install script監査、CIでのregistry/integrity/license照合・npm ci --ignore-scripts・Linux lifecycle manifest確認・audit・通常npm ci成功を採用証跡とする。cf/Wrangler/依存物の各ライセンスはそのまま適用。LGPL関連14件を含む依存バイナリ/node_modulesは同梱しない。生成物の外部再配布時は実bundle/NOTICE等を別検収。Kitの固定commit内の自作テンプレート17項目をGit blob一致と出所表示文字列で確認、第三者転載を示す記載なし（法的な出所保証ではない）。Factory全体・Cloudflare Kitへの追加MIT付与は行わない。今回の承認範囲は既存正本での所有者管理下評価と生成試験のみ。Basicや第三者へのソース再配布・新たな許諾・別Repoへの組込みは個別の権利確認と承認が必要。Auth/Sync/Storage/Schedulerは未実装の参照/契約であり成熟度を昇格しない。

### Pilotへの境界
実Worker/D1/認証provider・ログ/usage接続・Environment保護・個別Workerのaccount-owned tokenでの実cf互換性は未検収。実デプロイworkflowは存在しない。無料plan維持/R2未有効化/課金機能禁止/広域権限fallback禁止。新規APP-ID、実資源、権限変更、課金、本番、既存Wrangler一斉移行なし。APP-038 #27は現行アプリmainに反映せず隔離評価の証拠として保持し、APP-038担当のSupabase作業と競合させない。Pilotには対象と承認を明示してから個別PRを作る。
