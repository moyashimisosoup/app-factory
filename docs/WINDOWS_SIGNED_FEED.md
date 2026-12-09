# AF-Windows 署名付き公開フィード評価候補

Issue #36 / オンラインSetupの取得・真正性検証を既存の公開preview feed・CMS gate・ZIP inspectorへ接続する。正式配布や実行・導入は含まない。

## 固定信頼ポリシー

アプリの信頼されたSetup側（将来の署名済みビルド）に owner/repo、APP-ID、arch、channel、最低許容版、独立承認済みmanifest署名者証明書SHA-256を固定する。評価CLIはこれをローカルJSONから読む。ネットワークから取得した設定をそのまま信頼しない。秘密鍵/トークン不要。

```json
{"schema_version":1,"owner":"example-owner","repo":"example-app","app_id":"sample-desktop","architecture":"x64","channel":"preview","minimum_version":"0.1.0","manifest_signer_sha256":"<64 lowercase hex from reviewed policy>"}
```

既存preview profileの数値版を対象とし、固定tagのmanifest.json、manifest.p7s、APP-ID-update.zipを取得する。manifestと署名を先に取得し、既存verify_windows_manifest.ps1 (PowerShell 7) の独立pin、CMS暗号検証、EKU、Windows trust chainと失効検査に合格した場合に限ってZIPを取得する。配布元のAPI digestは通信整合性の検査であり、独立した真正性ではない。manifestのidentity/版/サイズ/ハッシュとarchive検査をすべて通す。未署名・信頼失敗・署名ファイル欠落・版降格・不一致は停止する。署名なしfallbackは設けない。

```
python scripts/windows_signed_feed.py --profile profile.json --policy pinned-policy.json --current-version 0.1.0 --output new-isolated-dir --confirm-network
```

Windowsの信頼できるPowerShell 7・既存CMS gateを含む管理済み実行環境が前提。現状は新規隔離フォルダへの取得・検査のみ。receiptは実行許可や署名検証の代替ではない。独立署名providerの正の信頼チェーン試験、PE署名の検査、最終検証から安全なworkerへの接続、UI・キャンセル、完全自動Setup、鍵更新、実機は別工程。自己署名ローカル評価を一般配布に転用しない。既存unsigned-preview profileを正式チャネルに昇格しない。

CI: Pythonオフラインfixtureで順序/失敗停止/不一致/版/明示ネットワーク承認を検証。CMS検証部分は模擬するため、既存Windowsの実CMS負の試験とは区別する。正式providerを使った正のend-to-end検証は未実施。新規ファイルのMIT適用は別レビュー。
