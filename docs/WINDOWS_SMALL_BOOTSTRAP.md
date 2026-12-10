# 小型ネイティブオンラインSetup（評価候補）

固定設定コントローラーを毎回手動展開させないため、.NET Framework 4.8 WinFormsの小型EXEから、承認済みの登録用Setupを取得する候補。利用者側にPython/PowerShell 7は要求しない。Windows標準PowerShellの既存PE gateをリソース同梱する。発行元・timestamp・Windows trust・独立SHA256/sizeが一致した場合だけ、利用者がインストールを選べる。通信と署名検証に時間制限、中止・再試行。GitHub Releasesの固定tag/assetを埋込、HTTPS・許可host・redirect上限、認証情報なし。ダウンロード先はLocalAppDataの隔離ディレクトリ。削除は既知ファイルだけ、再帰削除なし。

## ビルド契約

先にアプリ固有の固定設定コントローラーを作り、署名→登録用Inno Setup生成→署名。最終署名済みバイトのsize/SHA256と独立承認済み署名者SHA256を確認してから次の設定を生成する。小型bootstrap自体も署名して検証する。署名後に変更しない。

設定schema: schema_version=1、app_id、display_name、owner、repo、tag=setup-vX.Y.Z-preview、asset=APP-ID-controller-Setup.exe、size、sha256、signer_sha256。固定された登録用Setupを取得する方式であり、そのSetup内の共通コントローラーがアプリ本体の最新版を選ぶ。bootstrapとcontroller自体の更新・鍵ローテーションは別工程。配布元・hash・pinの変更は新しい承認済みビルドを必要とする。

```
python scripts/render_windows_bootstrap.py --config REVIEWED_BOOTSTRAP_JSON --output NEW_SETUP_CS
```

Windows .NET Framework cscで /target:winexe /platform:x64、System.Drawing/System.Windows.Forms/System参照、verify_windows_signatures.ps1 を同名リソースとして組み込む。通常ビルドにAF_FIXTURE defineを入れない。正式公開・署名契約・実アプリ移行は未実施。

CIは実際のnative GUI構築、1MiB以下、正確なバイトでもunsigned PEを拒否、改変拒否を検査する。CI-onlyビルドの検査入口は通常ビルドに存在しない。実ネットワークの正の正式署名配布、UI操作、既存の登録wrapperとのend-to-end、クリーンPC実機は別検収。実行ポリシーが禁止する環境では停止し、回避しない。新規コードのMIT適用は別レビュー。
