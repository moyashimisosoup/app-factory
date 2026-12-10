# AF-Windows 署名検査付きオンライン導入の評価アダプター

Issue #36 / #40・#41を既存の排他・隔離展開・試験起動・切替・旧版保持coreにつなぐ。専用の評価管理ルートに限定し、既存実アプリの移行、正式配布、発行元の信頼設定は行わない。信頼されたローカルprofile・feed policy・PE署名者SHA-256を別経路で設定する。Python/PowerShell 7がある開発・評価環境向け。最終の小型Setupでは信頼アンカーを固定し、同梱検証器を安全に呼び出すことが必要。

## 評価コマンド
```
python scripts/windows_online_install.py --profile profile.json --managed-root dedicated-managed --pe-signer-sha256 <independent-pin> install-latest --policy pinned-policy.json --download-dir new-isolated-dir --confirm-network --confirm-install
```

または prepare の取得済みフォルダ・選択した版profileを明示し apply-prepared を実行する。ネットワーク同意・導入同意を分離。最新版なしの場合は変更なし。ダウンロードフォルダと管理ルートは別。CMS・ZIPの再検証、既存状態の検査、展開後の実行可能ファイル全件のWindows信頼/署名者pin/timestamp検査を通過した後だけ既存の隔離smokeを実行する。失敗時は現行版の切替なし、pendingが残れば明示的な既存recover手順を使う。通常起動も別のlaunchコマンドでPE検査を行う。署名なしの既存workerを代用しない。

EXE/DLL/MSIの単一発行元pinに限定し、未対応実行形式（.pydやスクリプト等）やMZ偽装拡張子を拒否する。依存DLLが他社署名の場合は将来、独立承認済みのファイル別policyが必要。既存unsigned-preview schema/coreを正式channelへ昇格させず、状態ファイルの敵対的同一ユーザー書換えや旧workerからのアクセスは防げないため、管理ルートは本評価専用として運用する。信頼設定は変更しない。実証は架空ZIP/coreとmock CMS/PE/smokeの順序・失敗停止であり、正式providerでの正の署名試験、実行ファイル化、GUI、スタートメニュー登録、実機は未実施。新規コードのMIT適用は別レビュー。
