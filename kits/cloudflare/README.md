# Cloudflare Kit 0.1 — 選択式共通バックエンド基盤（評価）

正本は app-factory/kits/cloudflare。Windows Kit・web-minimalを置換しない。Basicは初期案内で参照し、権利レビューと固定commitによる同期が承認されるまではコピーしない。静的WebはPages標準。認証・同期・API・DB・定期処理の明確な必要がある時のみ追加。新規repo、Cloudflare資源、APP-IDを勝手に作らない。

## モジュール
| モジュール | v0.1実装 | 選択基準 |
|---|---|---|
| Core | cf 1.0.0 / Wrangler bundler 4.163.0 / Node 24、読み取りhealth、設定renderer・両mode dry-run | APIが必要 |
| Auth | verifierを注入するfail-closed契約・mock試験。実OIDC等未接続 | 個人データ/認証 |
| Database | D1の架空binding、初期SQL、SQLite migration/CAS/backup mock | 永続データ |
| Sync | 所有者・revision・operation ID・tombstone検証、Auth+Database必須。実D1原子処理未実装 | 端末間同期 |
| Storage | 権利/容量/アクセス契約のみ。R2未有効化 | 大容量blob |
| Scheduler | UTC・重複実行・冪等契約のみ。Cron未有効化 | 定期処理 |
| Monitor | 80%/100%閾値のpure function、監査契約 | 使用量・障害の可視化 |

```sh
python kits/cloudflare/scripts/render.py kits/cloudflare/profile.example.json NEW_DIRECTORY
cd NEW_DIRECTORY
npm install --package-lock-only --ignore-scripts
npm ci
npm test
python tests/database_test.py
npx --no-install cf cli search "list D1 databases"
npx --no-install cf build --mode staging
npx --no-install cf deploy --prebuilt --dry-run --no-provision
```

APP-000は架空fixture専用、実台帳に登録しない。出力先新規のみ。評価configは実account ID・remote_deploy=true・有料planを拒否。staging/productionのWorker名、架空D1 IDを別にする。Workers.dev・preview URL・Cron・外部ルートは未有効化。Core単独も生成可。依存の直接版を固定、初回CIはlockを生成してnpm ciするため間接依存の完全固定は未完。実採用PRでlockをレビュー・コミットして再現性を確保。cfの自動更新を行わない。

## 権限・実デプロイ（今回未実施）
MuseはMetadata Read-Onlyを原則。Content Read-Onlyは個別承認時だけ。cf cli search / help / schema / dry-runを先に使い、GETの結果は秘密・ID・ログ中の個人情報を除いて返す。実際の変更は行わない。既存OAuth権限を勝手に広げない。
GitHub ActionsはPRのbuild/test/dry-runに秘密を渡さない。実デプロイは別PRで対象アプリ専用の環境 cf-staging / cf-production、既存Worker/resource scopeのEditor、別アカウント/トークン/DB/Storage、デフォルトbranch限定、承認済みcommit、concurrency、権限と対象ID readbackを検証。実トークンはGitHub環境Secretのみ。実際に環境保護が使えるか（Private/プラン差含む）確認。不可能なら手動承認経路を保持し自動デプロイ停止。テンプレート deploy-candidate.yml.disabled は意図的に無効。実account設定・実既存Worker照合・lock・承認gate・stagingテストを別PRで実装後のみ有効化。cf deploy --no-provision はbinding自動作成を防ぐがWorkerそのものの存在確認の代替ではない。Admin/Create/Delete権限なし。--force禁止、設定・トラフィック分割の変更は別承認。本番はstaging受入後に別承認。CI/稼働はMuse不要。

## D1
SQLは順序固定・追加型、既存migration改変禁止。ローカルSQLite模擬を先行、D1実際のローカル環境は cf d1 migrations apply <reviewed-local-db-id> --local --dir ./migrations のように明示。cfは省略時にremoteを対象にするので注意。実stagingと本番DB ID照合・適用前bookmark/バックアップ・復元手順・行数/整合性確認・失敗時停止を別検収。FreeのTime Travelは7日、長期backupは別の承認済み非公開保存先へ暗号化して扱う。復旧は別承認、他アプリDBや本番の削除なし。

## Auth / Sync / Storage / Scheduler
実AuthではOIDC等の確立した認証providerの署名/issuer/audience/期限/失効検査、CSRF・CORS許可origin・セッション管理を選定。client user IDは信用しない。Syncはサーバーprincipalを所有者キー、CASとoperation receiptを同一atomic transaction、同一operation ID・異なるhashは拒否、競合409と差分再取得、tombstone保持、端末失効・暗号化・監査ログ最小化。local contractを実認証/同期と誤認しない。Storage/Schedulerは選択時に個別のquotaと権利をレビューし、実装するまでbinding/triggerなし。

## 無料枠・監視
Workers Free 100,000 requests/day、10ms CPU/invocation（公式2026-12-11照合）。D1 Freeは行読書込・保存量に日次等の制限、超過で失敗する。共有アカウントの予算とstagingを分離して考える。Workers spend limitは全Worker共有、請求の厳密上限ではなく他製品料金対象外、遅延やサブスクリプション料もある。無料枠の存在だけで課金リスクなしと判断しない。R2等の登録要件・支払方法を無断設定しない。警告80%、上限100%はKitの暫定方針。実測・アラート・停止設計は未接続。障害は公式statusとhealth/CIを調べ、同一障害で無限再試行しない。

## Muse / Session Deck 対応
非公開台帳に APP-ID、repo、kit commit、staging/prodのWorker/D1等の実ID、plan、所有者、最終監査時刻、権限範囲・usage・CI/health証跡、未検収/次の操作を記録する。Secret値、private URL、学校データを公開Repoに置かない。公開台帳は一般概要と公開可能な参照だけ。Museはread-only observationを提供、Session Deckが正本の対応を保持し、アプリ自体は依存しない。今回は架空profileのみ、実台帳/環境に未接続。

## Wrangler段階移行
既存Wranglerは継続使用。cf API監査と並行可能。対象repo/HEAD・lock・Worker/DB/ルート/秘密名・環境を読み取り監査。専用branchで cf migrate --dry-run を実行。承認後だけ実migration、TODO解決、旧config維持、local/staging build/dry-run比較、既存staging実検収、prod別承認。--force禁止。rollbackは従来config/lock/approved Worker versionを保持し、DB変更は別rollback計画。

公式資料: https://developers.cloudflare.com/cf/ 、https://developers.cloudflare.com/cf/agents/ 、https://developers.cloudflare.com/cf/ci/ 、https://developers.cloudflare.com/cf/projects/ 、https://developers.cloudflare.com/cf/wrangler/migrate/ 、https://developers.cloudflare.com/workers/authorization/ 、https://developers.cloudflare.com/workers/platform/pricing/ 、https://developers.cloudflare.com/workers/platform/spend-management/ 、https://developers.cloudflare.com/d1/reference/time-travel/ 、https://developers.cloudflare.com/d1/reference/migrations/ 。
