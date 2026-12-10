# アプリ固有オンラインSetup（固定設定評価候補）

Issue #36。PR #46のWindows標準検証と #44のGUIを再利用。利用者にURL、profile、pin、ダウンロード先を入力させず、開発者が独立レビュー済みの設定をビルド時に固定した entry.py を生成する。設定ファイルを同梱EXEの外から指定するモードはない。

- profile、公開preview feed policy、独立PE証明書SHA256を fixed-setup JSON としてレビュー。秘密鍵・認証情報は入れない。テンプレートの架空pinは試験専用で正式配布不可。
- render_windows_fixed_setup.py --config CONFIG --output NEW_ENTRY を実行。既存ファイルを上書きしない。設定はPython文字列リテラルへ埋め込む。PyInstallerの一体EXEに既存署名gateを同梱する。最終バイトへの正式署名・配布承認は別工程。
- 普通の起動は引数なしで日本語GUI。保存先はSHGetKnownFolderPathで得たLocalAppData内のAppFactoryEvaluation/APP-ID専用領域。初期準備は利用者の導入同意後、既存他アプリ領域は流用しない。固定設定のfingerprintを所有マーカーへ記録。変更/不明な既存ルートは停止。既存データの暗黙移行なし。--launch は別の明示起動入口で既存の署名gateを通す（スタートメニュー登録は未実装）。
- CIは設定検査、埋込、同意前の書込なし、所有マーカー、変更拒否、EXEビルド、--smokeで実WindowsのGUI構築とmanaged root未変更を確認する。実ネットワークや正式署名の正の試験、署名済みSetupの一般配布、署名付き固定ポリシーの鍵更新、実機、コンパクトなネイティブSetupと安定ショートカット登録、Basicは別工程。評価EXEはCIのみで公開しない。新規コードのMIT適用は別レビュー。
