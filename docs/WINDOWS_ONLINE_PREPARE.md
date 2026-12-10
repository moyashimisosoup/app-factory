# AF-Windows オンラインSetup準備・高水位チェック

Issue #36。PR #40の署名付きfeedを最新版選択・既存managed rootの読取り・引渡し直前の再検証に接続する。実行/インストールはまだ行わない。

- 取得元・APP-ID・arch・channel・証明書pin・最低版・管理先は独立したローカル信頼設定から与える。
- public previewのリリースを最大5ページ×30件で検索。数値バージョンで最大を選び、draft/非previewを除く。全ページを確認できない場合は停止。選択後に署名不正・欠落なら旧版へfallbackしない。
- 既存版はactiveだけでなく受入済みhigh-waterを読む。rollback後に中間版へ降格しない。pending復旧が必要なら通信前に停止する。既存managed root、実ファイル、identityを既存coreで検査。fresh rootには何も作らない。
- 独立CMS署名確認→本体取得→ZIP検査→引渡し直前の再署名/ハッシュ検証。既存版やパッケージが変われば停止。結果は証拠のみで、正式配布許可やworker実行トークンではない。
- UI連携用の段階イベント（確認、検索、認証/取得、再検査、完了/新版なし）をstderrにJSONで出せる。ネットワーク内のバイト単位進捗や非同期キャンセルは未実装。

```
python scripts/windows_online_prepare.py --profile profile.json --policy pinned-policy.json --managed-root trusted-local-managed-dir --output new-isolated-dir --confirm-network --progress
```

PowerShell 7と既存CMS gateが必要。署名の正のprovider試験は未実施。CIはネットワーク/CMSを模擬し、実際のZIP・既存coreの架空A/B/rollback状態・高水位・取得順序・改変拒否を検査する。実PEの発行元検査、正式署名ポリシー対応worker、安全な実行/初回登録、ネイティブSetupとGUI、実機、Basic連携は後続。既存unsigned-preview workerを正式配布へ昇格させない。新規コードのMIT適用は別レビュー。
