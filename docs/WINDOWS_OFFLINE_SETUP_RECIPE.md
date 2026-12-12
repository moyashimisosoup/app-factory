# 自分用・本体同梱型Setup（一括ローカル評価）

正式オンライン信頼を用意できない場合に、既存offline worker/launcher/installerとローカル署名を組み合わせる。初回は本体同梱のSetupを1個作る。管理WindowsだけにPython/PyInstaller 6.22.3、既存Inno Setup 6、.NET Framework cscが必要。ツールは自動購入・導入しない。Inno利用区分、依存物のNOTICE/SBOM、PyInstaller等の配布条件を本人が確認する。自作で権利を持つ初期アプリ、x64 preview/offline-fixture、互換rollbackに限定。既存アプリ移行は禁止。

```powershell
./scripts/Build-AFWindowsOfflineSetup.ps1 -Profile app-dist.json -ProfileSha256 REVIEWED_HASH -BuildRoot BUILD -ReviewedHashes reviewed.json -ReviewedHashesSha256 REVIEWED_PLAN_HASH -Icon app.ico -IconSha256 REVIEWED_ICON_HASH -DependencyNotice dependency-notice.txt -DependencyNoticeSha256 REVIEWED_NOTICE_HASH -CertificateThumbprint LOCAL_CERT -OutputDirectory NEW_DIRECTORY -OwnReviewedBuild -ToolRightsReviewed
```

既存Build-AFWindowsLocalPayloadで本体署名コピー・ZIP・CMS生成、専用launcher/worker生成・ローカル署名、reviewed manifest digestを初期Setupに固定、MITと独立レビュー済み依存物通知を同梱、Setup署名、最終hash/size/receiptの順。利用者PCの追加Python不要。自己署名は正式信頼ではない。Windows警告や組織規則を回避しない。CMSは同梱されるが、offline workerは独立承認したmanifest digestで検証し、正式オンラインtrustは変更しない。アンインストーラー自体の正式署名は別工程。署名済みSetupの公開承認ではない。通常更新は既存payload生成と、管理者ではなく本人の明示承認によるworker apply。自動ネット取得なし。互換性を維持し、同じ版のSetupを再導入しても最新版の状態を保全する。個別アプリの更新UI・保存/終了・通常ユーザー実機・依存物検収は別。

Hosted CIでは架空ソースと実ローカル署名で、Setup生成・初回導入・署名付きlauncher/worker/app・A→B・同じSetup再導入・rollback・削除・データ保全を検査する。fixtureのNOTICEは合成試験専用で実配布用ではない。有料契約、公開、trust登録なし。追加コードは以前の限定MIT対象外で、Basicへの複製は別権利レビューまでしない。


## 単一Setup入口（独立復旧評価候補）
`-IncludeMaintenanceSetup` を明示すると、署名済みの通常導入子Setupと
メンテナンス子Setupを内包した単一入口をさらに生成・署名する。
利用者が使用するファイルはreceiptの `setup.path` （`unified-signed` 内）のみ。
`install_setup` と `maintenance_setup` は内部構成・診断用の記録であり、
隣に配置する必要はない。通常のオプションなしビルドは変更しない。
導入登録の有無を検査して初回導入または修復・同梱版更新・同版再導入・
互換旧版復帰・中断整理・版管理記録復元・データ保持削除を提示する。再導入は同版修復後に
通常の導入エンジンを実行してリンクを再作成する。処理は逐次であり、
後半失敗時は修復済み本体を残し、再試行を案内する。
部分欠損登録・非標準導入先・破損state/receiptを推測して上書きしない。
silent操作は `/AFOPERATION=install|repair|update|reinstall|rollback|recover|restore-state|uninstall`
のうち明示した1操作のみ（導入状態が合うこと）。通常利用は日本語GUI。
既存ユーザーへの移行、正式配布、追加権利付与、物理PC検収は別。
