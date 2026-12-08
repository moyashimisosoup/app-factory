# Windows Kit 権利・署名判断（承認前）

2026-12-08 JST。以下は確認事項と候補であり、ライセンスの付与、契約、購入、実アプリへの複製・配布の承認ではない。

| 対象 | 確認結果・方針 |
| --- | --- |
| 自作共通ソース | App Factory GitHub API license=null、評価基準treeにLICENSEなし。Publicであることだけでは再配布許諾としない。オーナーが権利・出所・第三者コード混入を確認し、独立して許諾範囲を決定する。 |
| 許諾候補 | 自作共通部分のみMITを第一候補、特許条項を重視するならApache-2.0も比較。既存アプリのライセンス変更は不要。既存AGPL等の義務を解除しない。対象ファイル/権利者/NOTICEをレビューし、別の明示承認後にLICENSE/適用範囲を確定。 |
| Inno Setup | [作者の商用案内](https://jrsoftware.org/inno-setup/purchase)は商用利用者へ購入を求め、[条件](https://jrsoftware.org/inno-setup/purchase/terms)はproduction前の評価を区別。使用者、組織利用、CI、対象versionと規約を確認して採用判断。現キットは評価用。 |
| NSIS | [公式license](https://nsis.sourceforge.io/License)は主にzlib/libpng、一部圧縮モジュール等は別条件。商用対応候補だが、利用するmodule/plugin/配布物の条件と同等の安全機能の検収が必要。Inno評価版を即時置換しない。 |
| PyInstaller | [6.22.3 license](https://www.pyinstaller.org/en/stable/license.html)は生成bundleに例外を設ける。依存ライブラリや同梱Python等の許諾・通知は別途確認。固定依存一覧とSBOM、第三者通知を各アプリで管理。 |
| OSS署名 | [SignPath Foundation条件](https://signpath.org/terms)に沿って各OSSの資格を確認する。Publicだけでは資格を満たさない。Privateアプリや未承認対象へ転用しない。 |
| Private/一般配布署名 | [Microsoft Artifact Signing](https://learn.microsoft.com/en-us/azure/artifact-signing/quickstart)は日本の組織をPublic Trust対象に含む。日本の個人は同サービスの個人認証に地域制約があるため、本人の資格を確認し、他のCA/クラウド署名を比較。Private Trustは管理端末の信頼設定が必要。未契約。 |

## 承認と導入順序
A. 共通ソースの許諾範囲を確定（オーナー承認、出所レビュー、対象ファイルと第三者権利区分）。B. Inno継続またはNSIS等の選択（利用区分確認、必要なら購入別承認）。C. 個別Repoへの接続承認と実機検収。D. OSS/Privateそれぞれ署名provider選択、契約・費用・本人確認・アーティファクト外部送信の個別承認。E. 実署名・独立マニフェスト検証・公開承認。
A/B前にコードを他の配布アプリへ無断複製しない。D/E前に署名済み製品や警告解消を保証しない。認証情報はチャットやRepoへ保存しない。正式署名がない場合、署名必須channelを公開しない。個別既存アプリの既存運用を一律停止・変更する文書ではない。

## 2026-12-08 JST 決定記録（自作ソース限定）
本人の明示承認に基づき自作Windows共通配布基盤の列挙対象へMITを採用。[適用範囲・出所レビュー](WINDOWS_LICENSE_SCOPE.md)・[MIT全文](../LICENSES/AF-WINDOWS-MIT.txt)が正本。上記Aのうち列挙した自作ソースの利用許諾は確定。B以降（Inno等の実利用条件、個別導入、実機、署名、正式公開）は未確定。外部サービス契約・購入なし。既存アプリのライセンス変更なし。GitHub repo-level license=nullでも範囲限定のMITを否定しない。
