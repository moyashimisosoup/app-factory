# 固定Setupの安定起動登録（評価候補）

既存のper-user Inno評価インストーラーを再利用し、固定設定Setup EXEを安定したPrograms配下へ登録する。従来のアプリ・管理領域とは分離された af-eval-<APP-ID由来hash> と別の明示GUID。通常起動用ショートカット（--launch、既存PE検査とプロセスロック）と更新用ショートカット（引数なし日本語GUI）を分離する。デスクトップは任意、サインイン時自動起動なし。アンインストールはコントローラー・リンク・登録のみを除去し、AppFactoryEvaluation内の本体版・利用者データを保持する。

```
python scripts/render_windows_registration.py --config REVIEWED_CONFIG --payload BUILD/AF-Online.exe --wrapper-guid DISTINCT_UUID_V4 --reviewed-sha256 REVIEWED_CONTROLLER_SHA256 --output NEW_WRAPPER.iss
```

レビュー済み最終コントローラーと設定の組合せ、独立hashを入力。署名済み正式配布を意味しない。InnoのPublishDir/OutputDirPathはレビュー済み隔離ディレクトリを指定。コンパイル前後の入力・最終成果物hashを記録し、正式版はコントローラー署名→wrapper生成→wrapper署名の順序を守る。評価CIでは実際の固定設定EXEを同梱し導入・同一バイト再導入・リンク引数・インストール済みアプリ登録・画面smoke・削除・架空データ保全を検査。配布元アクセスと本体の実署名検証成功はまだ検査しない。既存コントローラーと異なるhashは明示移行まで拒否。独立した署名済み小型オンラインbootstrap、controller自体の更新、表示名の洗練、実アプリ内更新連携、正式provider正の試験、実機・Basic・ライセンス範囲レビューは後続。公開や既存アプリ変更なし。

検収上の暫定表示：Launch/Update のASCIIショートカット名で、Windows Shell COMが空の起動先を返した事象を切り分ける。日本語表示への洗練は実際のShell検収後。
