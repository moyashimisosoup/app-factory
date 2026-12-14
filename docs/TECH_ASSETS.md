# 共通技術資産カタログ（v0.1）

2026-12-11 JST 初回棚卸し。App Factoryをアプリ作成・配布だけでなく、実アプリで実証された共通技術を発見し、再利用する入口とする。**ここは索引であり、コードや運用台帳の新しい正本ではない。** 新規リポジトリ・全アプリ移行・有料契約を伴わない。

## 成熟段階と採用ゲート

| 段階 | 判断条件 | 許される扱い |
| --- | --- | --- |
| Experimental | 構想・隔離評価。失敗・未検証も記録 | 任意研究、標準推奨・自動導入なし |
| Preview | 固定版・依存lock・基本動作・CI・再現性・権利確認 | 明示選択の評価利用、実環境未検収を表示 |
| Pilot | 実アプリのstagingまたは実端末で採用検収、権限/データ分離 | 承認された対象のみ実用試験 |
| Stable | セキュリティ、復旧、保守、互換性、汎用性、配布権利・実環境証跡 | 条件に合う案件へ標準推奨 |
| Deprecated | 置換先、移行・終了条件、残る利用者の保護を明示 | 新規推奨なし、強制切替・削除なし |

成熟度は資産/版/用途別。同じ資産でもWeb公開と署名配布、監査とruntimeは別評価。CI成功だけでStableにしない。2件目の実アプリ評価は汎用性の有力な根拠だが、用途・実行環境を区別する。以下の初期分類は暫定、採用承認を意味しない。

## 初期棚卸し

| 資産ID・名称 | 用途・条件 | 正本・確認版 | 成熟段階・確認環境 | 採用・検証実績 | 権利・導入・今後 |
| --- | --- | --- | --- | --- | --- |
| WEB / Web Kit | 静的Web、Pages、将来PWA | [web-minimal](../templates/web-minimal/) / [Pages Actions標準](PAGES_ACTIONS_DEFAULT.md)、Factory main `80a4f694aac8be9890857c726a40f58b99f3ddaa` | Preview（ActionsテンプレートCI） | Basic案内Pages公開成功。新規対象の自動Source設定実地未検収 | 実際の対象に必要なファイルのみ、公開承認後。PWAは未共通化。全FactoryソースをMITとみなさない |
| WIN / Windows Kit | EXE・Setup・更新・修復・削除 | [START HERE](WINDOWS_KIT_START_HERE.md)、Factory `80a4f694aac8be9890857c726a40f58b99f3ddaa`。Basic [固定upstream](https://github.com/moyashimisosoup/app-factory-template/blob/de59fffc5f85b97fa4a4539086ed5ceaa2e883f3/kits/af-windows/UPSTREAM.json) | Preview（hosted Windows、署名済みoffline Setup合成A→B→rollback・削除） | [PR #57 CI](https://github.com/moyashimisosoup/app-factory/actions/runs/48677540681)、APP-038の隔離配布評価、Basicの[署名offline CI](https://github.com/moyashimisosoup/app-factory-template/actions/runs/48675916258)。実利用者PC/正式online未検収 | [限定MIT](WINDOWS_LICENSE_SCOPE.md)のexact blobのみ。#57新規コードは追加許諾未確認、Basic未同期。既存アプリGUID等維持。正式署名/依存通知/実端末は別 |
| CF / Cloudflare Kit | Workers/D1/KV/R2/API/infra/監査/デプロイ。静的Pagesを置換しない | [Preview #59](https://github.com/moyashimisosoup/app-factory/pull/59)、[APP-038評価PR #27](https://github.com/moyashimisosoup/time-estimate-checker/pull/27) | Preview（cf 1.0.0、Wrangler 4.173.1、Node 24.22.3固定。Core・合成評価限定） | Muse読取監査は本人報告、APP-007は監査対応付け、APP-038 [固定lock CI](https://github.com/moyashimisosoup/time-estimate-checker/actions/runs/48943819580) runtime12・audit0、[Kit CI](https://github.com/moyashimisosoup/app-factory/actions/runs/48943928917) 4 dry-run/64選択、全体CI成功 | [利用範囲・権利](../kits/cloudflare/README.md) 所有者の明示選択評価のみ。Basic同期/再配布・実staging別承認。既存Wrangler継続可 |
| SYNC / Sync Kit | バックエンド非依存の同期protocol、outbox、オフライン・競合・CAS・再送・履歴 | [APP-038](https://github.com/moyashimisosoup/time-estimate-checker) main `b0a9dfed46355365448c14e69c4ccf587a38b3ba` | Experimental（実DB/合成認証・ブラウザ評価、実端末/実provider未完） | [APP-038 CI](https://github.com/moyashimisosoup/time-estimate-checker/actions/runs/48746480742) / [CI](https://github.com/moyashimisosoup/time-estimate-checker/actions/runs/48746480871) 成功。共通採用未確認 | 実アプリ内の正本から評価後抽出。API adapter、ストレージ、protocol分離。未許諾コードはコピーしない |
| AUTH / Auth共通部品 | 本人確認、主体ID、アクセス制御、provider adapter | APP-038内の評価資産（SYNCと同じ確認版） | Experimental（合成JWT・gateway評価、実provider/Workers互換未完） | APP-038評価のみ、独立ライブラリ未採用 | 既存標準protocol/実証済みライブラリ優先。client申告IDを信頼しない。provider選択・秘密管理・権利確認後 |
| PIXEL / Pixel Puppet | 原画保持、ドット描画、アニメーション・runtime | [APP-039](https://github.com/moyashimisosoup/pixel-puppet) main `183eaa297fe5d483709538170aceef3e2d31fd3b`、Runtime APIは正本docs | Experimental（Node/Chromium CI成功、正式ライセンス・組込受入未完） | [CI](https://github.com/moyashimisosoup/pixel-puppet/actions/runs/48727208516) 成功。Shortcut Cat由来fixture、実公開版組込は未確認 | 正本Repoに実装を維持。Factoryにコード複製・新規Repo作成しない。権利・runtime契約/版を確認後導入 |
| DATA / Data Kit | Excel/CSV/JSON入出力・schema/匿名化・検証 | 候補。既存アプリの検証済み部品を調査してから正本決定 | Experimental（構想のみ、共通版なし） | 共通採用未確認 | 学校/個人データや非公開Repoを公開台帳へ載せない。既存ライブラリと実アプリ成果優先 |
| DESIGN / Design Library | 配色、モーション、アイコン、UI参考資産 | [Session Deck既存台帳](https://github.com/moyashimisosoup/session-deck/tree/main/docs/design-library) 確認版 `fb0cc3594681910feae63b47fbb8fe7180cb96ef` | Preview（資料索引・出典・検索、素材実装検収は個別） | 既存資料台帳あり。各アプリの実採用は未集計 | 資料別ライセンス/通知。素材・索引・本番ARTを区別。二重台帳や素材コピーを作らない |
| QUALITY / Quality Kit | CI、安全検査、回帰・受入・検収 | 既存Factory [CI](../.github/workflows/ci.yml)、[Windows検収](WINDOWS_ADOPTION_EVIDENCE.md)、各app CI | Experimental（部品は実績あり、独立Kit未抽出） | Factory/Basicおよび各appのCI。共通版の採用数は未確定 | 既存検証を参照・抽出、単一万能CIを強制しない。権利・対象環境別に採用 |

| AI-BRIDGE / AI Bridge | 任意AI入力案・本人確認・分析結果共有の薄い契約層。DATA/AUTH/SYNC/QUALITYを再利用 | [共通設計・採用基準](AI_BRIDGE_EXPERIMENTAL.md)、[評価票](AI_BRIDGE_ADOPTION_REVIEW.md) | Experimental（2app隔離モデル評価・共通境界候補、通常UI未接続） | [共有 #64](https://github.com/moyashimisosoup/app-factory/issues/64)、APP-040 [PR #8](https://github.com/moyashimisosoup/weather-wellness-checker/pull/8) 実モデル合成評価、APP-038 [評価 #50](https://github.com/moyashimisosoup/time-estimate-checker/pull/50) 実モデル合成評価、3者共通31境界CI成功。実利用UI/永続保存/共通module移植未検収 | 独立Repoなし。ローカルJSON・合成データ先行。外部接続/実データ/契約/公開/権利付与は別承認 |

## 役割・責務

- App Factory：このカタログ、必要時の選択基準、共通テンプレートの正本と検収ゲート。新規アプリでは該当資産の既存版を先に確認する。
- Basic：初心者向け選択案内と明示的に許諾された固定版の同梱。UPSTREAM.jsonなど既存のpin/権利照合を維持。上流の資産一覧を複製せず参照する。
- 各アプリRepo：固有の仕様・実装・CI、採用資産IDと固定版、必要な差分/互換性。実際に使っているものだけを採用として記録する。
- Session Deck：既存APP_PORTFOLIOのアプリID・進捗、デザインライブラリ。実Cloudflareリソース対応、権限範囲・監査結果は承認された非公開管理先。公開可能な概要と証拠のみリンク。別のアプリ台帳やデザイン索引を作らない。
- Muse：読み取り監査・コマンド検索/schema・調整。監査証跡を提供するが、実アプリ稼働・GitHub Actionsデプロイに依存させない。書込み権限を集中させない。

## 還元と更新（管理負担を最小化）

1. アプリで実用部品が生まれた時、既存資産ID/正本を検索し、用途・権利・既存互換性を確認。
2. 既存アプリ内でテストし、CI・対象環境・未検証を固定commit/PRで記録。汎用性が見込める範囲だけを抽出候補にする。既存資産を改良できるなら新規repo/Kitを作らない。
3. 抽出には権利と依存物確認、最小API、移植先評価、版固定、変更履歴・rollback方法を用意する。採用/成熟度昇格は証拠を添えた小さなPR。公開・リソース変更・有料契約は別承認。
4. カタログは新資産の採用、成熟度/正本/権利変更、重要な互換性・廃止時だけ更新する。毎コミット・毎チャットは不要。採用アプリの詳細や試験全件は各正本へリンク。現在不明は未確認と記載。
5. 更新は旧版を固定し、差分・破壊的変更・移行手順をレビュー。廃止は代替と終了条件を明記、旧アプリを一斉変更しない。

採用記録の最小形式（アプリの既存README/AGENTS/仕様文書の一節でよい）：資産ID / 固定版またはcommit / 使用範囲 / CI・実機証拠 / ライセンス / 制約・次の操作。機械可読lockやレジストリ自動検査は実際の規模・必要性が出てから検討する。

## CloudflareのPreviewからPilotへの条件

APP-038 #27のJWT/プロトコルruntime・レビュー済みlockの再現性はMuse監査と照合済み。Previewは所有者の認証情報なし評価に限る。実環境のPilotは個別承認・権利/実利用条件・対象Workerとトークンの検収が必要。cf採用は任意。互換性日付は実workerd上限と試験結果に従う。--temporary-account禁止。credentialなしPRのbuild/dry-run、権限分離、staging/本番別承認、アプリ別・環境別の最小権限、個別製品の無料枠/費用、Worker rollbackとDB復旧を分離。APP-007監査は2件目runtimeではない。Sync/Authはクラウドと独立した契約とし、APP-038実証から抽出する。Preview→Pilot→Stableを飛ばさない。
