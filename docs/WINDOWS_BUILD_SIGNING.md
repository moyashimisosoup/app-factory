# AF-Windows 標準ビルド署名（ローカル評価候補）

Issue #36 の新規Windowsアプリ優先方針。既存Signerを呼び出すビルド向けadapterで、正式な配布基盤ではない。新規アプリ・更新・Setup用の明示された自己所有EXEをまとめて署名できる入口を用意する。DLL/MSI、正式provider、署名付きmanifest、実アプリ導入は後続。

## 一度だけの準備
本人が既存Signerの証明書作成を承認し、CurrentUser/Myの証明書thumbprintを本人管理のローカル環境に設定する。秘密鍵は外部に出さない。信頼ストアは自動変更しない。自己署名は一般配布用の署名ではない。

## ビルドadapter
1. APP-ID、数値版、EXEのビルドとレビューを確定する。署名前にアイコン・バージョン情報を組み込む。
2. 独立してレビューされた原本SHA-256を以下の形式で用意する。同じ入力を盲目的にハッシュ計算して承認の代替にしない。

```json
{"app_id":"sample-app","version":"1.0.0","files":[{"name":"Sample.exe","sha256":"<reviewed 64 hexadecimal digits>"}]}
```

3. `Invoke-AFLocalBuildSigning.ps1 -AppId sample-app -Version 1.0.0 -BuildRoot <build> -ReviewedHashes <reviewed.json> -CertificateThumbprint <local thumbprint> -OutputDirectory <new local directory> -OwnReviewedBuild`。初回の評価では確認を表示。自動呼び出しの確認省略は本人が承認したビルド・対象範囲に限定する。
4. 新規出力に署名済みEXEコピーと local-signing-receipt.json が揃って初めて成功。原本や既存出力は変更しない。途中失敗は最終出力なし。隔離stageは診断用に残る場合がある。レビュー済みで並行変更しないビルドツリーのみ対象。
5. 署名結果は LocalEvaluationOnly、publication_authorized=false、production_eligible=false。未信頼の署名を信頼済みと表示しない。評価用コピーを一般配布しない。正式チャネルは独立したproviderと既存verify_windows_signatures.ps1の信頼・発行元pin・timestamp検査を必須とする。

## 初心者ガイドとの接続
Windows練習ルートは本人の署名方式選択→既存Signerの初期設定→無害なサンプルビルド→本adapter→署名状態表示、という小さな経路とする。Webだけなら不要。Basic本体の変更は担当セッションとの同期後。クラウドだけでローカル証明書を使用できるとは案内しない。

CIは一時Windows runnerの無害EXE/Setup fixtureを用いて同一証明書で別APP-IDと新版を署名し、誤ハッシュ・重複・ID不一致・WhatIf・既存出力拒否・元データ・信頼ストア非変更を検査。実機や正式配布の承認ではない。新規自作ファイルは既存MIT範囲に自動追加しない。