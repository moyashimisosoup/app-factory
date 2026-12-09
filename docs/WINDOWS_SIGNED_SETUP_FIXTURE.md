# AF-Windows 統合ビルド・配布の評価経路

Issue #36 / PR #38（ICO）と #39（ローカルビルド署名）をつなぐ統合fixture。既存のprofile schemaを変更せず、Inno評価テンプレートに任意の SetupIconPath コンパイラ引数を追加する。未指定は従来挙動。

1. 既知の架空ソースと独自の7サイズPNGからICO生成、EXEへ組み込む。
2. レビュー済みSHAを照合し、既存Signer経由で本体EXEを隔離コピー署名。
3. 署名済み本体を入力にInno Setupを生成（同じICOをSetupIconFileに指定）。
4. Setup EXEの最終バイトをローカル署名し、receiptを作成。署名後に変更しない。
5. 一般配布用信頼・timestampゲートがこのローカル評価Setupを拒否することを確認。
6. 日本語Setupの無人CI検収で、インストールされた本体が署名後のハッシュと一致すること、発行元、ショートカット、起動、アンインストール、架空データ保全を検証。

scripts/verify_windows_signed_setup_fixture.ps1 は GitHub-hosted Windows fixture専用。鍵を外へ出さず、信頼ストアを自動変更せず、署名済み成果物をupload/publishしない。自己署名のローカル評価であり、正式な発行元信頼・タイムスタンプ・SmartScreen警告消失・実機GUI検収を保証しない。新規コードのMIT適用は別レビュー。

次：共通オンラインSetupの固定信頼アンカー/署名付きmanifest/厳格なchannel、署名provider未設定時の拒否、Setupから安定workerへの接続、初回案内。既存のunsigned-preview ZIP生成器を正式署名パッケージ生成器と誤用しない。別途正式providerの承認と実アプリ移行が必要。
