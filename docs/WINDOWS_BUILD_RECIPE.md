# AF-Windows 標準ビルド一括実行（ローカル評価）

PR #47/#48/#49を連結。開発者の管理Windowsにて、レビュー済みの固定policy・ICO・ソース/ビルドツールと選択した自己署名証明書を用いる。事前に既存Signerで証明書を初期化する。Python/PyInstaller・Inno Setup・.NET Framework csc は開発環境のみ。利用条件/権利を確認して利用する。利用者PCへの追加導入を要求するものではない。

```powershell
./scripts/Build-AFWindowsLocalSetup.ps1 -Config reviewed.json -ConfigSha256 REVIEWED_HASH -Icon app.ico -IconSha256 REVIEWED_ICON_HASH -WrapperGuid DISTINCT_GUID -CertificateThumbprint LOCAL_CERT -OutputDirectory NEW_DIRECTORY -OwnReviewedBuild
```

生成順: 固定controller（ICO）→ローカル署名→署名後hashで登録wrapper生成（ICO）→正規配布名へ変更→wrapper署名→最終bytes/sizeと署名者pinでbootstrap policy生成→小型native Setup（ICO）→署名→最終3成果物のhash/size/receipt。入力hash・コピー、別GUID、署名結果、全成果物、最終wrapperとbootstrapの一致を確認。既存成果物上書きなし。失敗時は診断用の作業ディレクトリが残るが、最終receiptは発行しない。自分のレビュー済み生成物に限定し、任意外部EXEを署名する機能ではない。

**ローカル評価署名は正式信頼・timestampを満たさないため、現行の小型Setupの実配布検証を通らない。** CIは同じ非公開fixture certで3成果物を作り、署名者一致、正式信頼拒否、GUI smokeを確認する。公開/アップロード、信頼ストア変更、正式署名契約なし。実アプリ本体のビルド/署名とCMS署名manifest生成、正式providerでの正の検証、app内更新、Basic連携、実機、MIT範囲再レビュー、Inno利用条件の確定は後続。一般公開向けは署名providerで同じ順序・最終bytesの信頼検査を通す専用経路が必要。
