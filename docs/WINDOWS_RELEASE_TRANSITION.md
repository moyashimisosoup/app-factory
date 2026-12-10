# AF-Windows 正式配布移行：provider選定と最終候補検収

2026-12-11。#52までの評価基盤は自己署名の生成と拒否試験を含む。現行profileはpreview/unsigned-previewの評価契約を維持し、正式チャネルの完成・一般配布の承認ではない。

## 正式署名の判断（PE / CMSを別に確認）
| 候補 | 現行固定証明書pinとの関係 | 次の判断 |
| --- | --- | --- |
| SignPath Foundation | 適格OSSの候補。Publicだけでは不十分。 | 個別アプリの条件/ライセンス/署名ポリシー、認められるPE/CMSの形式、artifact origin、証明書更新を確認。 |
| Microsoft Artifact Signing | 証明書が日々更新されるため、現行leaf SHA256固定方式にはそのまま接続不可。 | 日本の組織/個人それぞれの資格、費用、安定発行元IDの検証方式を確認。汎用CMSの提供を仮定しない。 |
| CA発行コード署名証明書＋承認済みHSM/トークン/署名サービス | 固定leaf方式と整合しうるが、証明書更新とCMS対応が必要。 | 日本の個人/組織の認証資格・総額・API/非exportable鍵・timestamp・detached DER CMS対応を確認。 |
| 自己署名 | 暗号学的検証と正式信頼は別。 | ローカル評価専用。正式配布拒否を維持。 |

公式参照: https://signpath.org/terms.html 、https://docs.signpath.io/artifact-configuration/reference 、https://learn.microsoft.com/en-us/azure/artifact-signing/quickstart 、https://learn.microsoft.com/azure/artifact-signing/concept-certificate-management 。SignPathの公式リファレンスは detached CMS の create-cms-signature を Semantic Code Signing 向けと明記。無償OSS契約で利用できると仮定しない。Foundationの無償資格は全コンポーネントのOSI承認ライセンス、非デュアルライセンス、非独占コード（system libraries例外）、継続保守・既発行等を要求。MicrosoftのPublic Trust個人は米国・カナダ居住に限定、日本は組織としての資格が必要（2026-12-11確認）。契約・支払・本人確認・外部送信は別承認。日次更新証明書に対し候補ファイルからpinを取り出して信頼する対応は禁止。日本の個人開発の代替調査先に Certum Standard Code Signing / OSS向けCode Signing (https://www.certum.eu/en/code-signing-certificates/ ) を追加。日本の本人確認・適用用途・CMS/自動CI対応・価格・更新条件は未確定。OSS割引証明書を非OSSへ転用しない。CMSは現行gateで現在有効なコード署名証明書・チェーン・失効確認が必要。PEのtimestampとCMSの有効期限を別管理。鍵更新/長期保守の設計は正式provider決定後。

## Provider非依存の候補検査
外部で承認済み署名を実施した場合、署名後の6ファイルを専用ディレクトリへ揃える（AF-Online.exe、APP-ID-controller-Setup.exe、APP-ID-Setup.exe、APP-ID-update.zip、manifest.json、manifest.p7s）。独立レビュー済みの固定config、bootstrap-policy、全6ファイル名をキーにsize/sha256を持つ reviewed-assets.json を別経路で準備。候補ファイルから自動的に期待値を作って信頼しない。

```
python scripts/windows_release_review.py --config REVIEWED_CONFIG --bootstrap-policy REVIEWED_BOOTSTRAP --folder FINAL_ASSETS --reviewed-assets INDEPENDENT_REVIEW
```

既存のWindows CMS/PE gateで、独立leaf pin/Windows trust/失効/EKU（CMS）/timestamp（PE）、版・manifest・ZIP、wrapper最終bytesとbootstrap policy、展開したroot EXEの署名、全ファイルの前後hashを確認する。ZIPは一時検査領域に限定。実行・インストール・公開しない。署名providerへの接続、署名済みwrapper内のcontroller同一性、EXE内部policy、由来・依存物・実際のCI/端末検収は別。成功receiptは正式公開許可でも正式チャネル昇格でもない。CIの正経路は署名検証mockで、実際の負の署名試験は従来fixtureを維持する。

## 採用完了ゲート
1. 権利: 限定MIT既存37対象と後続差分を照合し、追加の明示許諾を得る。Innoの実利用区分とCI利用条件、Python/PyInstaller/依存/素材の通知とSBOMを確認。https://jrsoftware.org/inno-setup/purchase/terms 。商用利用の購入判断は別承認。
2. 正式provider: 上記PE/CMS双方の資格・費用・署名policy/鍵更新を決め、秘密は管理環境に保持する。
3. 正の候補試験: 署名済み実成果物を本検査に通し、署名済みwrapper内の同一controllerとbootstrap内部設定を再現可能なビルド/検収で照合。正式チャネルschema・ライフサイクルを別実装/レビュー。
4. 専用の無害な実アプリで非管理者Windows（追加Python/PowerShell 7なし）にてオンライン初回導入、アプリ内保存終了、A→B、失敗/中断/rollback、再導入/削除・データ保持、実際の再起動を確認する。既存アプリ移行なし。
5. [検収レコード](WINDOWS_ADOPTION_EVIDENCE.md)に固定kit/app commit・CI・実機・最終成果物・権利/providerの証跡を記録。旧版の検収を流用しない。公開承認は別。Basicへの同期も担当HEADと権利確認後。
6. Web側は [Pages Actions標準](PAGES_ACTIONS_DEFAULT.md) がmain済み。専用管理credentialの設定と承認済み実対象のSource読戻し・デプロイURL検収が未完。

この文書は契約・ライセンス変更・公開・既存アプリ移行を承認しない。追加実装の権利範囲は未確定。

後続ソースの機械的な差分照合は [権利確認台帳](WINDOWS_RIGHTS_REVIEW_INVENTORY.md) に集約した。オーナーの追加許諾・第三者由来レビューが完了していないため、既存限定MITの範囲は変えていない。
