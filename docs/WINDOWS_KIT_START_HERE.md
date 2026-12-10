# AF-Windows 評価基盤 v0.1 — 導入の入口

2026-12-08 JST。共通基盤の評価実装を統合。正式な製品配布・各アプリの移行・ライセンス付与・署名サービス利用を承認する文書ではない。

## 固定する評価基準
評価対象の実装 commit: `e081c638be3291947771adf2e326231e34e2641e`。PR #28（初期基盤）、#31（検収・初期設定）、#30（既存配布契約監査）を統合した実装。PR #30の統合前 HEAD 9e3fced2c146ea4a62b36be982445ab4b7abcfee の総合CI [47978169803](https://github.com/moyashimisosoup/app-factory/actions/runs/47978169803) と公開パッケージ監査 [47978169754](https://github.com/moyashimisosoup/app-factory/actions/runs/47978169754) は合格。統合後 CI [47983869227](https://github.com/moyashimisosoup/app-factory/actions/runs/47983869227) は本書作成時点で最終結果未確認。採用時には最新のCIと固定commitを再確認する。schema/kit version は 0.1.0-prototype のまま。正式release/tagの発行ではない。

## 入口を一本化する
| 対象 | 手順 |
| --- | --- |
| 新規Windows | プロファイル生成 → 個別ビルド・保存/終了・smoke adapter → 共通package/installer/worker → 検収 |
| 既存Windows | 既存GUID、install/data/update path、asset形式を維持 → ローカル成果物監査 → 実際の旧版から更新 → 互換性が確認できる部分だけ導入 |
| Private/offline | 同じ品質ゲート。実データ・成果物・認証情報を公開側に送らず、承認された配布元またはoffline経路。 |
| App Factory Basic | 権利確認後に同じ固定kitを採用。個人設定、作成PAT、運用Repoの機密情報は同梱しない。 |
| Web/PWA | Windows Setup/EXEは対象外。 |

1. [標準仕様](WINDOWS_DISTRIBUTION_STANDARD.md)を確認し、権利・使用条件を[判断表](WINDOWS_RIGHTS_AND_SIGNING_DECISION.md)でレビューする。実アプリ採用の承認前は評価のみ。
2. 新規アプリは `scripts/render_windows_profile.py` で app-dist.json、distribution-plan.json、DISTRIBUTION.md を生成。固定した候補のcommitが確定後に `--kit-commit` と `--app-commit` を両方指定して acceptance.json を生成できる。既存のファイルは上書きしない。未承認のコードを個別Repoへコピーしない。
3. [既存アプリ監査](WINDOWS_EXISTING_APP_ACCEPTANCE.md) は既存ZIPを変更せず読取り専用で検査する。公開済み資産の観測値は最新リリースではなく固定された歴史的fixture。個別Repoのbuild出力へ使う場合も別承認・権利確認後とする。
4. [検収契約](WINDOWS_KIT_ACCEPTANCE.md)と[検収レコード](WINDOWS_ADOPTION_EVIDENCE.md)で候補のapp/kit commit、版、最終artifact、CI、実機、データ互換性を記録。実アプリを非管理者Windowsで確認する。record_completeは独立証明・公開許可ではない。旧版検収は新版へ流用しない。
5. 署名必須版は署名・発行元・マニフェストの真正性を別ゲートで確認。未署名fallbackは禁止。ネットワーク確認と更新適用は別、実アプリの配布・公開は別承認。

## 完了の境界
評価基盤はコード/合成試験/公開既存資産の読取監査まで。現状は x64、評価用Inno、offline unsigned-preview、新規共通形式、既存2アプリの読取り監査。自由な固定ドライブ配置、production signed worker、真の公開署名、private feed、実機検収、実アプリのデータschema移行は未完成または個別評価。全アプリ自動移行、release自動発行、証明書契約は行わない。

過去の設計PR #29 は参照資料。追加の要件（更新確認既定OFF、明示適用、段階別進捗、初回アンカー保全、SBOM/最終hash、供給元/署名の鍵更新、更新・削除競合試験）を標準仕様の補足に集約し、実装済みと混同しない。新しい実装は既存mainを起点にする。

## 自作ソースの利用許諾（2026-12-08）
[MIT適用範囲](WINDOWS_LICENSE_SCOPE.md)・[MIT全文](../LICENSES/AF-WINDOWS-MIT.txt)。自作共通部分の許諾を確定し、既存アプリのライセンス・依存物・ツール利用条件は維持。再利用にはMIT通知保持、最新候補での権利・CI照合、個別導入の承認と実機検収が必要。評価基準commitは旧時点のコード証跡であり、MIT付与文書を含む最新レビュー済みcommitを固定して利用する。

## 現行の新規アプリ向け評価入口（2026-12-11）
PR #47〜#51 の統合基盤を使用する [新規Windows標準配布ビルド](WINDOWS_NEW_APP_BUILD.md) を追加。実装基準commit `3f03293681cd914422b4d05681436696d79bd8bf` は一括Setupと本体CMSの統合地点。採用時はこの後の一括入口の実装commitと最終CIを照合。上記2026-12-08の基準は歴史的な証跡。正式チャネル・正式公開・権利範囲拡張を意味しない。

## 正式配布への移行入口
新規一括ビルド入口の統合commitは `eebe96f06e8f99947785f7414c40e262a74f780a`。統合後CI [48633628505](https://github.com/moyashimisosoup/app-factory/actions/runs/48633628505) と [48633628544](https://github.com/moyashimisosoup/app-factory/actions/runs/48633628544) 成功。正式採用前は [最終署名候補検査とprovider選定](WINDOWS_RELEASE_TRANSITION.md)・[後続権利確認台帳](WINDOWS_RIGHTS_REVIEW_INVENTORY.md) を参照する。これは正式リリースの発行ではない。
