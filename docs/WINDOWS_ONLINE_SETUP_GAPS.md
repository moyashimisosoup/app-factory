# AF-Windows 共通配布の差分・起動アイコン評価

Issue #36（2026-12-09）。既存評価キットを置換しない。PDF Worksの先行仕様は挙動の参照だけとし、AGPLコード・素材はコピーしない。

| 項目 | 既存の正本と現状 | 次に埋める差分 |
|---|---|---|
| 初回Setup | Inno fixture、安定起動点、bootstrap | ランタイム不要の小型オンライン導入UI、署名付きfeed、任意配置・再導入・削除 |
| 公開feed | windows_public_feed.py、匿名preview取得、独立承認済みSHA必須 | 信頼済みmanifestによる新版認証、進捗・中止・再試行、初回導入と接続 |
| 更新 | windows_update_core.py / worker、架空A/B/C切替とrollback | 実アプリのsave/exit・health・データ移行・GUI、実機 |
| 署名 | PR #37、署名コピーのローカルGUI、署名/CMS fixture | 本人実機、複数ファイル、正式providerと承認 |
| アイコン | PDF Works先行実績、既存SetupはEXEアイコン参照 | 本PRのICO生成器、次にSetup/EXE/shortcut/タスクバーの共通組込みと検査 |
| CI | 既存配布契約、bootstrap、署名・復旧fixture | 署名後の最終バイト、オンライン導入、実アプリ・署名必須channel |

オンライン取得と公開署名は別。既存の独立承認済みSHA必須を緩めない。同一配布元のハッシュだけを真正性として自動適用しない。署名契約・信頼ストア変更・正式配布・実アプリ移行は別承認。

## アイコン評価候補

権利確認済みのSVG等の原型をアプリ側に保存し、任意の承認済みレンダラで正確な正方形RGBA8 PNGを7サイズ出力する。各サイズの可読性をレビューする。入力名は icon-16.png、icon-24.png、icon-32.png、icon-48.png、icon-64.png、icon-128.png、icon-256.png。PNGは非インターレースで、画像処理ツールの不要な付加メタデータを除いたもの（sRGB/gAMA/pHYs/cHRMのみ許容）。原型のレンダリングや権利判定自体は本候補に含まない。

```
python scripts/windows_icon_pack.py <png-dir> <new-app.ico>
python -m unittest discover -s scripts -p 'test_windows_icon_pack.py' -v
```

Python標準ライブラリのみで、16〜128pxを32bit BGRA DIB（透明ANDマスク）、256pxをPNGとして格納する。サイズ、CRC、展開上限、透明ピクセル、ICO directoryと出力の非上書きを検査する。素材の信頼性や実際の視認性は別検収。既存CIのunittest discoveryで構造/異常入力を検査し、Windowsでは.NET Framework cscで架空EXEへの組込みと起動も試験する。Windows compiler以外の環境では組込み試験をskipし、実機合格とは扱わない。

次の工程：各ビルドadapterに同一のICOを明示指定し、Inno SetupのSetupIconFile、安定launcher、実アプリのwindow icon、ショートカットのアイコン参照、更新後・アンインストール登録まで検収する。既存profileの厳密schemaや既存アプリの配布方式は変更しない。

新規ファイルは独立した評価候補であり、既存MIT列挙範囲を自動拡張しない。再配布前に所有者の権利確認と明示的なscope更新を行う。外部素材・依存なし。正式配布・実アプリへの導入・実機検収は未実施。
