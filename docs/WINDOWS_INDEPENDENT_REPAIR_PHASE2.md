# 独立復旧 Phase 2：本体同梱型メンテナンスSetup候補

Phase 1の同版修復コアを既存の署名済みoffline Setup一括生成に接続する。
`-IncludeMaintenanceSetup` を明示すると通常Setupに加え同じ検証済み
worker・profile・manifest・ZIPを内包した `<app-id>-Maintenance.exe`
を生成し、同一ローカル証明書で署名し、既存receiptへhash/sizeを追加する。
元のSetupを変更するのではなく、固定起動点の故障と独立した外部入口を
先行評価するための任意の同梱成果物である。新しい更新エンジンは作らない。

日本語選択画面：同一版を修復／同梱版に更新。元の署名済みSetupと
メンテナンスSetupを保管する。署名・独立確認した配布物hashを検証してから
実行する。無署名fallback、ネット取得、trust登録、公開は行わない。
CMSを内包するが、offline実行の信頼境界は従来同様、検証済み外部Setup
に固定したmanifest digest。正式オンライン署名の検証を代替しない。
自動化時は明示的な /AFMAINTENANCE=repair または update が必要。

登録済み標準導入先、HKCUアンインストール登録、managed identity/state、
共通排他と高水位を検査する。workerはSetupが一時領域に展開したものだけを
使用し、既存launcher/workerは実行しない。修復は正確な元の版・receiptが
必要、更新は既存active/previous正常かつhigh-waterより新しい版に限る。
更新拒否時の降格や別チャネルへの移行はない。データ・設定・既存登録と
固定runtimeには書き込まない。固定runtimeに故障がある場合、現在は
通常Setupでの再導入を別途行う（正常なlauncherなどの現行条件が必要）。

Hosted CI候補：未登録拒否、無指定のsilent拒否、破損本体とworkerから
外部Setupで同版修復、通常Setup再導入、破損workerから新しい版へ更新、
旧版修復・同版更新の拒否、rollback、OSアンインストール、データ保全。
GUI実機、固定launcher/worker/登録の一体復元、破損pointer/receipt復旧、
破損旧版からの直接更新、独立削除、非標準導入先、正式配布は未検収・未実装。
追加権利確認前はBasicに同期しない。
