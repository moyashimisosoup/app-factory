# 新規Windowsアプリの標準配布ビルド（評価）

App Factoryの標準開発タスクは、本体ビルド・配布の二系統を最初から設計に入れる。次の新規アプリでは、既存のアプリ固有ビルドで自己所有EXEを生成した後、固定policyとレビュー済み原本を使って一括生成する。

## 初回の開発者操作
1. 固定APP-ID/UUID・データパス・smoke/save/exitを確定。権利・ツール条件、採用する不変kit commitを確認。既存アプリは対象外。
2. 自分用評価では既存Signerでローカル証明書を初期化。公開用途の場合は正式PE署名providerとCMS署名方式を別に承認・準備する。秘密鍵は送信しない。
3. 固定設定は fixed-setup.example.json を参照。ローカル評価ではmanifestとPEのpinを選択した同一証明書のSHA-256にする。APP-ID/版/所有者/Repo/版下限と別wrapper UUIDをレビュー。自分用の評価では公開されない配布元もあり、オンライン取得成功は主張しない。
4. 独立レビュー済みconfig/ICO/本体EXE hash planを渡し、管理Windowsで以下を実行する。PowerShellの確認操作は承認済み自作ビルドのみ。

```powershell
./scripts/Build-AFWindowsLocalDistribution.ps1 -Config fixed-policy.json -ConfigSha256 REVIEWED_CONFIG_HASH -Icon app.ico -IconSha256 REVIEWED_ICON_HASH -BuildRoot BUILD -ReviewedHashes reviewed.json -ReviewedHashesSha256 REVIEWED_PLAN_HASH -WrapperGuid DISTINCT_UUID -CertificateThumbprint LOCAL_CERT -OutputDirectory NEW_DIRECTORY -OwnReviewedBuild
```

本体の署名済みZIPとmanifest/CMS、固定controller、登録wrapper、小型Setupの6ファイルを生成し、共通の署名pin・APP-ID/版・最終バイト・asset名・bootstrap anchorを横断照合した distribution-receipt.json を出力。受入試験用の記録であり公開許可ではない。署名のないfallbackなし。失敗時は隔離出力が残るが総合receiptなし。アプリ本体のソースビルド、依存DLL署名、controller更新/鍵ローテーションは別契約。

## 更新時
通常の本体更新は Build-AFWindowsLocalPayload.ps1 を用いる。既存固定controllerは変更せず、版、APP-ID、データ互換性と信頼pinを維持。再生成した別controllerの上書きは現評価wrapperが拒否するため、明示移行まで行わない。

## 終了判定
評価CIで一括生成・署名・最終バイト・GUI smoke・正式信頼拒否を確認。これは正式providerによる正のオンライン導入ではない。一般配布前の残ゲートは、(a) 新規/変更ソース権利とInno等の実利用条件、(b) 独立承認したPE/CMS provider、(c) 正の署名検証とオンラインA→B/復旧、(d) 非管理者実機とデータ保全、(e) アプリ内更新の固有adapter、(f) 公開承認。Basicは権利と担当HEAD照合後にこの入口を案内する。Webは別のPages Actions標準を使用。正式配布・資格情報・契約・公開を自動化の名目で省略しない。
