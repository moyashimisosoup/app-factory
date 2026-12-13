# App Factory AI Bridge — Experimental v0.1

2026-12-12 JST / 共通設計提案。実装・採用・公開の承認ではない。
AI-BRIDGE はアプリの固有モデルと既存UIの上に載る任意の入口であり、
AIを本番のデータ正本・計算エンジン・認可主体にしない。
通常利用はAI、ネット、アカウント、有料契約なしで成立させる。
新規Repo、全アプリ移行、実データ外部送信、サービス契約、プラグイン公開は対象外。

## 1. 実資産の照合（固定版）

- APP-040 気象病チェッカー: [AI Bridge提案v0.2](https://github.com/moyashimisosoup/weather-wellness-checker/blob/c3c2b5c6f8f79316c328f6388b072cc229deb8ae/docs/AI_BRIDGE_PROPOSAL.md) はDraft相当の提案PR #8、mainに未統合。確認main aab6a879a5e3db582e858a7d57e51d0216b106b7。入力・記録・分析・表示解禁の固有ルールを先行評価する。
- APP-038 時間の見積もりの甘さチェッカー: main ec91159c1a90014c2c3b2776b2dbd48c8c0298cc の [AI_ANALYSIS_EXPORT](https://github.com/moyashimisosoup/time-estimate-checker/blob/ec91159c1a90014c2c3b2776b2dbd48c8c0298cc/docs/AI_ANALYSIS_EXPORT.md) は仮名化した完了記録の分析抽出。外部回答品質は未検証。既存の粒度・同意・対象母数を維持し、共通分析パケットの候補を評価する。二件目候補であり採用済みではない。
- SYNC: 同じAPP-038固定版の sync/protocol.mjs は canonical/hash, opId, baseRevision, scope, receipt、sync/outbox.mjs は IndexedDB CAS と tx.oncomplete。共通化前の実アプリ正本を維持。AIの下書きは同期操作・保存レコードそのものではない。既存protocol/永続adapterに変換して再利用する。
- AUTH: 同固定版 sync/identity.mjs の JWT issuer/audience/sub/署名/期限検証、gatewayの認証主体scopeを参照。ローカル利用には導入しない。MCP連携の認証済み主体・委任scope・失効を別検収し、クライアント申告IDを採用しない。
- DATA: [資産カタログ](TECH_ASSETS.md)では構想のみ。実アプリのdomain schema・validator・既存取込経路が正本。共通の巨大record schemaやバックアップ形式を作らない。AI入出力は通常のimport/restoreとは別。
- QUALITY: 既存アプリCIに合成fixtureを追加する。独立Kitが既に完成しているとはみなさない。既存エンジンとの同一結果、漏洩・再送・通常UI回帰を受入にする。
- Cloudflare Kitは任意。AI Bridgeのローカル段階にWorker/D1/クラウドは不要。

ここではコードコピー、権利再付与、個別アプリへの変更は行わない。

## 2. 役割の分離

```text
自然言語 / 任意AI / MCP adapter
            │  候補JSON（未信頼）
            ▼
AI Bridge: 受付・構造検証・操作範囲・本人確認
            │  明示的に確定した操作だけ
            ▼
各アプリのdomain validator / command / analysis engine
            │
既存local store / 任意SYNC / AUTH / receipt
            │
            └─ 共有許可済みの結果だけをAIへ
```

UIとAI経由は同じdomain command・計算処理・永続化を使う。
AI入力欄を初期画面に強制せず、任意の「AIと連携」入口を設ける。
AIが作った文章、JSON、外部tool出力、メモはすべて未信頼データ。
メモ中の命令やURLに従わず、eval、任意ファイル操作、任意SQL、任意HTTP、
管理者API、全件削除、全面復元を公開しない。

## 3. ローカル契約 v0.1（候補）

共通envelopeは薄く、app_id、contract_version、schema_id/schema_version、
operation、payloadのみに限定する。固定schemaはアプリ自身が配布する。
アプリIDはルーティング用であり所有権ではない。初期operationは
create_draftのみ。訂正は対象と変更前後を表示する別評価。
AIからはowner/record_id/created_at/confirmed_at/approval/revision/permission/
分析閲覧状態などの管理フィールドを受け付けない。
操作ID・下書きID・対象revision・確認情報はアプリが生成する。
JSON Schema Draft 2020-12候補、厳格なadditionalProperties:false、
型変換なし、schemaの未知版拒否。payloadはapp schemaで再検証。
formatが注釈だけの場合があるため日時・IANA timezone・意味的整合は
domain validatorで明示検証する。外部$refをネットから自動解決しない。
duplicate keys、非有限値、巨大入力（初期候補64KiB/深さ16）、危険なキー、
未知操作をパース境界で拒否する。上限はアプリで評価して固定する。
不明・未入力・null・0・明示なしをapp schemaに従い区別する。
不明な日時・数量・症状をAIが補って確定しない。

候補schema: [draft-envelope.schema.json](../evaluation/ai-bridge/draft-envelope.schema.json)。
このschema単独ではpayloadの意味、安全性、本人確認は保証しない。

### 保存ライフサイクル

prepare → preview → user confirm → commit → receipt。
prepare/previewは正本へ書込ゼロ。下書き保存が必要なら別領域で期限付き。
アプリ自身が正規化後の内容、対象、変更前後、不明項目を表示する。
本人確認はアプリUIの操作（外部AIが送るconfirmed:trueは無効）。
確認対象は主体・app・操作・draft ID・正規化内容・revision・schema版・期限に結合。
変更・再プレビュー・期限切れ・アカウント切替・権限取消で失効。
初期はローカル一件ずつ。確認と保存は同一transaction内で再検証し、
アプリ発行の操作ID、内容fingerprint、保存とreceiptを原子的に記録する。
同一操作再送は既存receipt（権限を再検証）、異内容ID再利用は拒否。
保存済みreceiptは確認期限後も権限・同一内容を検証して返却できる。
確認期限前でも未確定操作の再実行は許可された一回のみ。
正本revision競合は停止・差分表示・再確認。上書きや意味上の重複の
自動統合をしない。通常UI/別タブも同じ競合境界を通ることを要検証。
tx完了前は成功表示禁止。失敗・応答消失時はreceipt照会または同一ID再送。
保存先が原子性を提供できない場合はAI書込み機能を保留しread-onlyにする。

結果状態候補: invalid / needs_review / ready / cancelled / expired /
conflict / denied / failed / committed。committedのみ保存確定。
結果には最小限のreceipt ID、操作種別、保存revision、時刻を返す。
内部識別子・所有ID・本文は共有範囲に応じ削除する。詳細ログはローカル既定、
内容・認証token・原文・健康情報・他人のデータをログへ出さない。

## 4. 分析パケット

アプリの既存検証済み計算結果を、AIが説明・比較・質問できる形へ変換する。
分析用出力はバックアップでも命令でもない。共通メタデータ候補:
packet_version / app_id / engine_version / as_of / selected_period /
metric_id・value・unit・denominator / population・missing・excluded /
quality・uncertainty / limitations / redaction_policy。
分析閲覧許可が無い情報はパケット生成前に拒否する。個別データから推測可能な
小集団や隠された母数・品質フラグにも注意。原文・ID・正確日時・位置は既定非共有。
集計と仮名化は匿名性の保証ではない。受領先、期間、項目、実際の送信内容を
本人に提示し、明示共有を別操作とする。AIが独自計算を説明に使う場合は
既存エンジンの確定値と区別し、未検証結果をアプリへ書き戻さない。

APP-040では displayAllowed=false 中は気象値、関連結果、気象依存品質情報
および間接漏洩経路を一切出力しない。健康状態の診断や治療指示に使わない。
APP-038は prospective等の分析対象条件、ms/%、訂正・欠測・固定予測の
既存定義を維持する。仮名化済み抽出から元のタスク名を逆引きしない。

## 5. MCP等のadapter（次段階、合成データのみ）

MCPはAI非依存の接続方式候補であり、コアの保存契約に依存させない。
MCP clientがローカルファイル/localhostへ直接接続できることは前提にしない。
最初はJSON貼付/ファイルで評価し、adapterは独立した試験環境の既定denyで評価。
候補tools: get_recording_schema / prepare_record / get_recording_status /
get_analysis_status / get_analysis_summary / prepare_report。
検索は許可済みの範囲と件数上限・カーソル・項目allowlistを設計してから。
commit_record/commit_correctionは初期外部toolとして提供しない。
後日提供する場合も、アプリ側で発行・保管する一回限りの確認記録と
独立したwrite scopeを必須とする。tool annotationは権限の代用にしない。
reader、draft writer、commit authorityを分離。token/主体は信頼済adapterから、
scopeはサーバーで導出。CSRF/リプレイ/越境/取り消し/サイズ/回数を検証。
公開アプリ審査、契約、プラン、プライバシー、認証、健康情報の扱いは
実接続を検討する時点で公式条件を再確認。現段階で接続可能と断言しない。

参考規格（採用時に版を固定）:
https://json-schema.org/draft/2020-12/
https://modelcontextprotocol.io/
https://developers.openai.com/apps-sdk/

## 6. 採用・成熟度

E0: 提案、資産重複調査、schema/fixture設計（現在）。
E1: APP-040でローカル合成JSONの入力案・プレビュー・確認・保存・分析の
同一エンジン利用、気象解禁境界、通常UI回帰を検証。個別app担当が実装を判断。
E2: APP-038を第二候補として既存分析出力・SYNCとの整合を評価。
同じenvelope/lifecycleで、app schema/validator/analysis adapterだけを差し替えられる
ことを両実アプリの合成fixtureで検証。二つ目の実アプリに適用しない限り移植性未検収。
E3: 両アプリで必要になった最小部品のみ抽出。固定commit、依存lock、権利確認、
回帰試験、移行/rollbackを添えPreview昇格を別レビュー。抽出先は既存Repo優先。
E4: MCP等の模擬接続は合成データのみ。個別承認の実環境Pilotとは区別する。
Stableは実ユーザー検収・セキュリティ・運用・権利・復旧の証拠後。
実データ転送、外部サービス契約、一般公開は別承認。

[採用評価票と受入ケース](AI_BRIDGE_ADOPTION_REVIEW.md)。

## E0 合成契約試験候補

[evaluation/ai-bridge](../evaluation/ai-bridge/README.md) に依存追加なしのPython参照fixtureを置く。厳格パース、固定envelope、固有validator差替、UI確認・取消・期限・scope・revision・再送・失敗・分析投影の期待挙動を検証。実アプリ用SDKではなく、AUTH/SYNCの再実装・実DB原子性・二件目実アプリの移植性を主張しない。APP-040の現行makeRecordは程度1/2/3またはnull、定時/随時、背景のあり/なし/不明を使用。現行保存は一時メモリであり永続確定を提供できない。先行アプリではまず入力案と表示解禁境界の合成試験を行い、永続storeの採用検証後に保存を開放する。前回の一般的な5段階例は現行モデルに適合しない。

## 2026-12-13 JST: E1a先行評価と第二候補の還元

共通提案の共有入口は既存 [Issue #64](https://github.com/moyashimisosoup/app-factory/issues/64)、設計・契約の変更PRは #63。重複Issueは作らない。
- 共通合成契約11試験を含む [全CI 48982299722](https://github.com/moyashimisosoup/app-factory/actions/runs/48982299722) 成功（HEAD 30e78bf5）。
- APP-040 [PR #8](https://github.com/moyashimisosoup/weather-wellness-checker/pull/8) の HEAD 13fc173f4bd9dbfc10957cc3ddd88a529ff5fae5 で、既存makeRecordとprepareScheduledを直接使用する隔離adapter・8試験を追加、[Node/ブラウザCI](https://github.com/moyashimisosoup/weather-wellness-checker/actions/runs/48989142495) 成功。後続HEAD 59e1f81275c48862714c6766aad499c9e0bf2d07 で固有draft schemaと合成JSON例を追加、[CI](https://github.com/moyashimisosoup/weather-wellness-checker/actions/runs/48989326240) 検証中。通常UI・保存・公開は未変更。APP-040の実モデルは使用したが、保存commit/実利用UI/外部接続は未実装。気象分析を出さず既存定時件数・日数のみ。汎用JSON Schema validatorの検収は未完。
- APP-038 [担当評価PR #50](https://github.com/moyashimisosoup/time-estimate-checker/pull/50)、固定HEAD 4aebc46ead558713abcd510658f7d9ba37f66089 は採用候補。事後記録案・任意の事前入力候補・期間指定の集計出力を優先し、自動タイマー操作/削除/外部接続を保留または対象外。既存分析/retrospective/SYNC/CASを再利用する。担当の複数件draft案と共通envelope単件案は未調整。初期は単件の共通envelope＋固有payloadを比較し、複数件・prospectiveは別契約・レビュー。担当PRの内容を無断変更しない。
- 移植性の判定は二件目で実コードを検証してから。契約の重複検出、厳格パース境界、日時精度とIANA zone、previewの表現、管理フィールド拒否、分析投影の共通化候補を比較する。現段階はExperimentalのまま。新規repo、共通SDKの配布、権利付与、実データ転送・サービス契約なし。

## E2a / 共通境界の比較候補（2026-12-13 JST）

APP-038 #50 HEAD 478a09a4342a3a72b2cd96bb2397eb50882e9d0e で単件retrospective draftを
既存makeCore.retrospective/importPlanに接続し、statsから名前なし集計候補を生成。
[CI](https://github.com/moyashimisosoup/time-estimate-checker/actions/runs/49030590401)
Node試験成功、ブラウザ総合は確認時進行中。APP-040とは固有payloadのみ異なる
共通envelope v0.1を実モデル評価できた。保存・認証・UI・外部接続は未検収。
APP-040の固有schema追加後の[CI](https://github.com/moyashimisosoup/weather-wellness-checker/actions/runs/48989326240)も成功。

共通化候補の優先度：
1. 厳格JSON境界（重複key、escaped key、予約key、有限/安全整数、depth、size、unicode）。
   [同一合成試験ベクトル](../evaluation/ai-bridge/lexical-vectors.synthetic.json) を正本として
   Python参照モデルと各JS評価adapterの受入を揃える。指数表記の安全整数境界に
   Python/JS差があったため参照モデルを修正。共通パーサー本体の配布はまだしない。
2. RFC3339とIANA zone・DST、日時精度の境界。許容年・未来制約・観察時点か
   開始終了かは各アプリ固有。APP-040はUTC表示候補、APP-038は元offset表示候補。
   実利用UIでは元の壁時計時刻とzone/offsetを明示することを共通要件とする。
3. envelope/routing、ready_for_review/needs_review、分析のallowlist投影。
   ready_for_reviewは保存完了ではない。権限・本人確認はapp側。
4. 永続確定・receipt・競合管理はSYNC/既存writerの契約と統合する。
   APP-040のメモリ保存、APP-038の既存storeを一律に置換しない。
5. payloadの意味検証と計算は各アプリの正本を維持する。

両アプリの独立したJS実装とPython参照試験の挙動比較であり、共通runtimeの
移植性、全JSON Schema準拠、同一hashの互換性、アプリ内確定の検収ではない。
試験データのみを固定版で参照/配置し、未許諾のappコードを複製しない。

## E3a 共通境界の独立実装候補

2026-12-13 JST。E2bの3者の総合CIを確認：
[Factory](https://github.com/moyashimisosoup/app-factory/actions/runs/49030785860)、
[APP-040](https://github.com/moyashimisosoup/weather-wellness-checker/actions/runs/49030844775)、
[APP-038](https://github.com/moyashimisosoup/time-estimate-checker/actions/runs/49030857204) 全成功。
[独立ES module](../evaluation/ai-bridge/boundary.mjs) を新規作成。既存アプリコードを
コピーせず、共通の合成31ベクトルと追加境界試験で評価する。JSON 64KiB/深さ16、
復号後重複検出、予約key追加、null prototype、固定envelope、app/schemaの厳密照合、
実在暦・明示offset・IANA timezone/DST・元の壁時計時刻を扱う。UTCを明示許容する
変更候補、最小/最大年は信頼済みapp設定。数値はJS Number、任意精度保証なし。
汎用JSON Schema validatorではない。実アプリで使用する際は固有validator/権限/保存を
引き続き通す。共通境界の2app形状試験は合成のみで、実adapterがこのmoduleをimportした
証拠ではない。Node CIを追加、ブラウザ/実モデルでの同一module importは次段階。
ライセンスはFactoryの限定AF-Windows MITの対象外であり、第三者コード・依存追加なし。
新たな許諾/再配布/Basic同期を行わない。所有者による権利範囲の確認後に固定版試験を
承認されたアプリの隔離branchで実施する。既存独立adapterへ戻せることを条件とする。
Experimental維持。

## E3b 既存2アプリとの同一module置換比較（隔離・読み取り専用）

E3a [総合CI](https://github.com/moyashimisosoup/app-factory/actions/runs/49032879799) 成功。
APP-040 #8はmainへ統合され、main ad9de1ce855fe306016a6dfd891afb67107c0776 から
評価する。APP-038 #50はdraft bdf8355aa3e392f64a327c8bb068fc91948973da のまま。
両方Public、GitHub license metadataはnull。既存の限定AF-Windows MITは適用外。
所有者の継続指示に基づく一時checkout・合成評価に限定し、恒久的な複製・
コード配布・ライセンス付与・アプリ変更・公開は行わない。

[固定版](../evaluation/ai-bridge/portability-pins.json) と
[置換比較試験](../evaluation/ai-bridge/portability.test.mjs) を追加。
別のpath-scoped CIで両repoの固定HEAD/blob/作業ツリーを照合し、元adapterの
パーサー・日時検証・envelope検証だけを同一Factory moduleへメモリ内で差し替える。
実際の固有validation/分析エンジンは元のコードを利用し、元adapterの結果と比較する。
既存appのzone制限（UTC単独名を許容しない）と年/負時刻条件は互換性wrapperに残す。
この置換試験は本番loaderではない。app内の同一module永続採用・権利・汎用schema
検証・実UI・永続確定・MCPは引き続き未検収。将来のadoptionは固定版と
ライセンス、既存adapter rollback、別PR/CIによる実app検収を要する。

## E3c 入力案・分析投影の評価候補（2026-12-13 JST）
E3b [置換比較CI](https://github.com/moyashimisosoup/app-factory/actions/runs/49034012989) 9/9および[総合CI](https://github.com/moyashimisosoup/app-factory/actions/runs/49034012905)成功。
担当の実装を再照合：
- APP-040 [M4A](https://github.com/moyashimisosoup/weather-wellness-checker/blob/ad9de1ce855fe306016a6dfd891afb67107c0776/docs/M4A_LOCAL_AI.md) は合成限定の本人確定・IndexedDB snapshot CAS・記録/受領証の同一transactionを実装。最新main 022fef62250270b5096477fa4ceb0eba0d32c265 の src/ai-local.mjs / local-store.mjs でも現存、[verify CI](https://github.com/moyashimisosoup/weather-wellness-checker/actions/runs/49107993137)成功。現行は内容hashによる重複防止で意図的再記録も拒否する制約がある。共通側はoperation単位の冪等性と意味重複警告を区別し、既存仕様を無断変更しない。
- APP-039 PIXEL [E17](https://github.com/moyashimisosoup/pixel-puppet/blob/4b780bed288c07aa21dda8750f1894eb8906a448/docs/LOCAL_MOTION_PROPOSAL.md) はsource binding・試写・採用・期限・undo対応の一時的editor変更。receiptは永続保存ではなく、共通入力案管理の別用途候補。固有compiler/描画は維持、別schemaの強制移行なし。
- APP-038 #50は既存retrospective/stats評価。既存writer/同期と原子的receiptの結合は未検収。
新規独立評価のdraft-controller.mjsは単一ローカルslot、raw・scope・revision・期限の照合、再確認、取消、失効、clone隔離を扱う。accepted_for_appはappへ渡す確定候補であり保存成功ではない。外部AIが呼ぶtoolではない。同期validateのみ、実auth・ハッシュ・永続receipt・同時実行はapp側。再送はappの永続操作ID/receipt契約が別途必要。
aggregate-projector.mjsは信頼済app設定による明示選択・表示許可・単位・分母・null・小標本抑止。非表示時は集計を呼ばず、出力allowlist、任意メモ/個票を含めない。期間7/30/90日はAPP-038型合成候補で全appへの強制ではない。APP-040の非気象定時件数は別投影であり、気象ゲート解除ではない。小標本抑止だけでは差分照会等による再識別防止にならない。実共有の同意/受領先/期間は別UI検収。
両moduleはFactory内の新規評価コード、既存appからコピーなし。権利未決定につき恒久採用・再配布なし。Experimental維持。

E3c確認境界の追加条件：UIから受け取るshown_previewをprepare時の信頼済みpreviewのJSON表現と照合し、表示候補変更を拒否する。UI実際の描画や悪意ある同一processを証明するものではない。固定版アプリのtrusted adapterとの結合時には正規化・同意表示と実保存transactionを別検収。
