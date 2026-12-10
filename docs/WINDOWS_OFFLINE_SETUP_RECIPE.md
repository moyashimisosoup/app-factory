# 自分用・本体同梱型Setup（一括ローカル評価）

正式オンライン信頼を用意できない場合に、既存offline worker/launcher/installerとローカル署名を組み合わせる。初回は本体同梱のSetupを1個作る。管理WindowsだけにPython/PyInstaller 6.22.3、既存Inno Setup 6、.NET Framework cscが必要。ツールは自動購入・導入しない。Inno利用区分、依存物のNOTICE/SBOM、PyInstaller等の配布条件を本人が確認する。自作で権利を持つ初期アプリ、x64 preview/offline-fixture、互換rollbackに限定。既存アプリ移行は禁止。

```powershell
./scripts/Build-AFWindowsOfflineSetup.ps1 -Profile app-dist.json -ProfileSha256 REVIEWED_HASH -BuildRoot BUILD -ReviewedHashes reviewed.json -ReviewedHashesSha256 REVIEWED_PLAN_HASH -Icon app.ico -IconSha256 REVIEWED_ICON_HASH -DependencyNotice dependency-notice.txt -DependencyNoticeSha256 REVIEWED_NOTICE_HASH -CertificateThumbprint LOCAL_CERT -OutputDirectory NEW_DIRECTORY -OwnReviewedBuild -ToolRightsReviewed
```

既存Build-AFWindowsLocalPayloadで本体署名コピー・ZIP・CMS生成、専用launcher/worker生成・ローカル署名、reviewed manifest digestを初期Setupに固定、MITと独立レビュー済み依存物通知を同梱、Setup署名、最終hash/size/receiptの順。利用者PCの追加Python不要。自己署名は正式信頼ではない。Windows警告や組織規則を回避しない。CMSは同梱されるが、offline workerは独立承認したmanifest digestで検証し、正式オンラインtrustは変更しない。アンインストーラー自体の正式署名は別工程。署名済みSetupの公開承認ではない。通常更新は既存payload生成と、管理者ではなく本人の明示承認によるworker apply。自動ネット取得なし。互換性を維持し、同じ版のSetupを再導入しても最新版の状態を保全する。個別アプリの更新UI・保存/終了・通常ユーザー実機・依存物検収は別。

Hosted CIでは架空ソースと実ローカル署名で、Setup生成・初回導入・署名付きlauncher/worker/app・A→B・同じSetup再導入・rollback・削除・データ保全を検査する。fixtureのNOTICEは合成試験専用で実配布用ではない。有料契約、公開、trust登録なし。追加コードは以前の限定MIT対象外で、Basicへの複製は別権利レビューまでしない。
