# APP-035｜App Factory 共通基盤の ChatGPT 向け引継ぎ

2026-12-14 JST

## ChatGPT に渡す依頼文

> APP-035 の共通技術基盤開発をこの引継ぎから再開してください。GitHub の `moyashimisosoup/app-factory` を正本とし、最初に Draft PR #63 と #61 の最新 HEAD・CI を読み戻してください。既存 PR の実装を起点に、下記の残課題を合成データ・隔離環境で進めてください。レビュー可能な差分と検証結果を GitHub に残し、GitHub だけで次の ChatGPT セッションが再開できる状態にしてください。承認が必要な操作は、下記の承認境界に従ってください。

## 正本と開発の進め方

- 共通基盤は [App Factory](https://github.com/moyashimisosoup/app-factory)、Basic は [app-factory-template](https://github.com/moyashimisosoup/app-factory-template)。引継ぎ時点の Factory main は [`587e767`](https://github.com/moyashimisosoup/app-factory/commit/587e7676f372b703297eaa8619f02b81fadbfe69)。[資産カタログ](TECH_ASSETS.md) と [リポジトリ運用規則](../AGENTS.md) を参照する。
- ChatGPT を開発の入口とし、既存 Draft PR と履歴を読み、変更・試験・レビューを GitHub 上で追跡する。開始時は最新 HEAD と CI を確認し、終了時は GitHub に反映されたコミット・CI・保留事項を記録する。ローカル検証を行った場合も、正本として参照するコードは GitHub のコミットに固定する。
- APP-035 は [Session Deck の公開台帳](https://github.com/moyashimisosoup/session-deck/blob/main/docs/APP_PORTFOLIO.md) に登録済み。非公開の作業 ID が必要な場合は所有者の記録で照合してから扱う。公開資料にはチャット URL、非公開 ID、資格情報、実データを記載しない。

## AI Bridge（Experimental）

開発の入口は [Draft PR #63](https://github.com/moyashimisosoup/app-factory/pull/63) と [Issue #64](https://github.com/moyashimisosoup/app-factory/issues/64)。
引継ぎ時点の HEAD [`70e1b6f`](https://github.com/moyashimisosoup/app-factory/commit/70e1b6f2efcd7a17769ce1b754802449c27703eb) で、[Factory CI](https://github.com/moyashimisosoup/app-factory/actions/runs/49195923792) と [固定2アプリ置換比較](https://github.com/moyashimisosoup/app-factory/actions/runs/49195923875) は成功。
PR の E3d/E3e には操作単位の再送制御、内容重複の確認、IndexedDB の原子的な保存と受領証、再読込、Chrome の複数タブ競合を扱う評価がある。E3e では未確定の確認は再読込で失効し、保存済み受領証は照会・再送できる。

[評価ブランチ](https://github.com/moyashimisosoup/app-factory/tree/evaluation/ai-bridge-commit-receipt) [`f730d3b`](https://github.com/moyashimisosoup/app-factory/commit/f730d3be92a54aa71891be78b509f81fc0896dc8) には、並行して検証した共通契約と Chrome 試験がある。アプリ・主体・scope に結び付けた操作参照と、未確定の確認を保存して再読込後に復元できる設計案を比較できる。公開前の手元検証では JavaScript 57件、Python 180件、Chrome 3回が成功した。#63 と重なる試験や部品は、差分を確認して必要なものだけ取り込む。

次は、保存済み受領証の再送を維持しつつ、未確定の確認を再読込で失効させるかを契約として決める。本人確認・権限取消・操作 ID・対象 revision の結び付きを検収し、APP-040 の既存 IndexedDB と APP-038 の既存 writer／SYNC に対する隔離アダプターの受入項目を整理する。APP-040 の内容重複拒否と、APP-038 の同一内容の意図的な再記録は各アプリの要件として扱う。通常の UI と既存保存経路を維持し、実アプリに固定版を配置する前に権利と導入範囲を確認する。

## Windows Kit（独立オフライン評価）

開発の入口は [Draft PR #61](https://github.com/moyashimisosoup/app-factory/pull/61)。
引継ぎ時点の HEAD [`08f4001`](https://github.com/moyashimisosoup/app-factory/commit/08f40014a61f9659f2dd7dca62d3d0fd7586b17c) で、[Factory CI](https://github.com/moyashimisosoup/app-factory/actions/runs/49196070088) と [ローカル署名用の合成 CI](https://github.com/moyashimisosoup/app-factory/actions/runs/49196070172) は成功。
PR では、健全な導入から独立して保存した元の所有記録のハッシュを使う復元を評価している。この復元の Setup への接続が次の作業。

[評価ブランチ](https://github.com/moyashimisosoup/app-factory/tree/evaluation/windows-receipt-recovery) [`fb9fc3e`](https://github.com/moyashimisosoup/app-factory/commit/fb9fc3e8640d10510fe69f833f194c2d7f9f776d) には、所有記録復元の Setup 操作案と、アンインストーラー・削除ログを事前保存して登録ハッシュで復元する操作案がある。公開前の手元検証では Python 197件と PowerShell 構文検査が成功。追加した署名付き Setup の通し試験は手元では未実行。

次は #61 の独立した元の記録を信頼する条件を採用し、Setup への接続と署名付き通し試験を進める。同版という情報だけで元の所有記録を推定しない。アンインストーラー復旧の案は独立した差分として #61 と比較する。事前保存した正しいコピーと現在の登録が揃う場合に限り復元し、部分的な OS 登録の復旧、旧管理 root からの移行、一般ユーザー権限の GUI 検収を別々に追跡する。

## Cloudflare Kit と承認境界

- Cloudflare Kit は Preview。資格情報不要の模擬評価を継続する。実サービスの設定変更、デプロイ、移行、権限追加、課金は別途承認。
- 今回の GitHub 共有は評価コードと引継ぎの保存。main への統合や正式配布、Basic への正式同期、新しいライセンス、実アプリへの恒久導入、実データの外部 AI 送信、MCP・プラグイン公開は別途承認。既存の AF-Windows 限定 MIT の範囲は [範囲表](WINDOWS_LICENSE_SCOPE.md) に従う。
