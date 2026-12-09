# AF-Windows ローカル署名支援（Issue #36 評価候補）
目的：本人の実機評価用コピーだけを署名し、信頼設定・公開・署名契約と分離する。Windows PowerShell 5.1を初期対象。組織端末では管理者ポリシーを尊重し、無効化や実行制限の迂回をしない。

1. scripts/New-AFLocalSigningCertificate.ps1 は CurrentUser/My に非エクスポートRSA3072・コード署名用の自己署名証明書を生成する。実行前確認、WhatIf対応。Root/TrustedPublisherへ登録しない。
2. scripts/Sign-AFLocalExecutableCopy.ps1 は自己所有のレビュー済み未署名EXEの独立確認済みSHA-256、明示証明書thumbprint、未存在の別名出力を要求する。原本を変更せず、同名上書きしない。第三者バイナリの署名や既存署名の置換、更新ZIPの差し替えは禁止。署名前後ハッシュとWindows署名状態、TrustVerifiedを表示。
3. Windowsの信頼ストア設定は別操作。NotTrusted/UnknownErrorは有効な発行元確認済みという意味ではない。署名したコピーは公開配布しない。SmartScreenの警告消失を保証しない。
4. CIの一時ランナーは無害な自作Fixtureのみで試験。信頼ストア非変更、誤ハッシュ、WhatIf、コピー署名、既存出力拒否、元ハッシュ維持を確認する。鍵や署名済み成果物のアップロードは行わない。

## 個人用の実行例（レビュー済み環境のみ）
まず New-AFLocalSigningCertificate.ps1 を実行して確認し、表示された証明書thumbprintを控える。公式Releaseの検証済みSHA-256を別途確認する。Sign-AFLocalExecutableCopy.ps1 へ InputFile、ExpectedSha256、CertificateThumbprint、OutputFile、OwnReviewedArtifact を指定する。標準では確認プロンプトが表示される。ローカル評価のためにファイルをコピーし、署名後も公式ハッシュは元EXEのもの。TrustVerified=false の場合は未信頼と明示する。信頼登録や証明書の更新・削除は本機能の範囲外。

## 一般配布
[SignPath Foundation公式条件](https://signpath.org/terms)を確認。OSI承認ライセンス、保守実績、既存リリース、署名対象の由来、アンインストール、MFA、役割分担、署名ポリシー、手動承認が必要。PDF WorksはSetupのアンインストール手順・配布条件/署名対象/ポリシー等を個別レビューする。参加承認・無償利用・SmartScreen警告消失は未確定。契約・費用・アーティファクト送信は別承認。共通の署名済みチャネルには既存verify_windows_signatures.ps1と署名manifest検査を利用する。署名支援は未署名fixtureの評価であり、正式署名機構や信頼ストア導入済みではない。

参考：[New-SelfSignedCertificate](https://learn.microsoft.com/en-us/powershell/module/pki/new-selfsignedcertificate)、[Set-AuthenticodeSignature](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.security/set-authenticodesignature?view=powershell-5.1)。
新規の自作スクリプトは既存MIT列挙範囲へ自動追加しない。再配布条件は対象ファイル単位でレビューし、別途許諾を確定する。

## 簡易GUI（評価候補）
Windows PowerShell 5.1で `scripts/Start-AFLocalSigner.ps1` を実行。証明書作成/選択、EXEの参照・単一ファイルドロップ、独立確認済みのSHA-256入力、所有確認、別名保存、署名状態表示を一画面に集約。管理端末の実行制限や信頼設定は変更しない。250MB以下、単一EXE、手動ハッシュ入力に限定。CIは画面構築のみ、実ユーザー操作は未確認。複数ファイルと非同期UIは後続。
