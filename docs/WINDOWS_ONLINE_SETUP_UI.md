# 日本語オンラインSetup評価画面

PR #44。取得・導入adapterを呼び出すTk評価GUI。配布元接続と導入の明示確認、実バイト進捗、検証・導入の段階表示、取得中の中止、再試行・明示復旧を備える。ネットワーク/署名検証中は既存のタイムアウトまで中止が遅れる場合がある。管理状態の更新開始後は中止不可とし、強制終了しない。中断した取得物は新しい隔離先に残す。復旧は既存coreの明示操作であり削除・署名の迂回ではない。

開発評価用の信頼済みローカルprofile、policy、PE pin、専用managed rootと既存download rootを指定して起動する。CLIの指定と確認が必要で、一般利用者向けの固定信頼アンカーと実アプリ固有Setupは未完成。

```
python scripts/windows_online_setup_ui.py --profile profile.json --policy pinned-policy.json --pe-signer-sha256 <reviewed-pin> --managed-root dedicated-managed --download-root existing-isolated-download-root
```

CIは既存PyInstallerを使用してPython/Tkと既存署名検証スクリプトを同梱する評価EXEをビルドし、--smoke で画面構築・終了のみ検証する。公開/アップロードしない。実際の署名検証には別途信頼されたPowerShell 7が必要。小型ネイティブSetup、固定信頼アンカー、正の正式provider、実際のGUI操作とネットワーク/署名導入検収、ランタイム同梱の権利確認、起動リンク登録、アプリ内更新UI、Basicへの連携は別工程。新規・変更コードのMIT適用は別レビュー。
