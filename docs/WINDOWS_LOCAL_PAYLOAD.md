# AF-Windows アプリ本体・更新ZIP・CMS署名（ローカル評価）

既存の自己所有EXE署名adapterと明示allowlist ZIP生成器をつなぎ、実際の署名済みEXEのバイトを収録したZIPと、そのmanifest.jsonのdetached CMS manifest.p7sを生成する。一度設定した非exportableローカル証明書を再利用する。署名対象は独立レビュー済みのroot EXEのみ、DLL/他社依存/スクリプト/個人データは対象外。

```powershell
./scripts/Build-AFWindowsLocalPayload.ps1 -Profile profile.json -ProfileSha256 REVIEWED_HASH -BuildRoot BUILD -ReviewedHashes reviewed.json -ReviewedHashesSha256 REVIEWED_PLAN_HASH -CertificateThumbprint LOCAL_CERT -OutputDirectory NEW_DIRECTORY -OwnReviewedBuild
```

元EXEを変更せず、署名コピー、ZIP収録memberのhash一致、manifestのSHA256/RSA CMS、正確な署名者・最終archive/manifest/signatureのhashとsizeを照合する。成功receiptだけを発行する。CMSの暗号学的検証成功とWindowsの信頼は別であり、ローカル自己署名は正式配布gateに拒否される。信頼ストア変更・未署名fallback・公開なし。署名付きmanifestの一般公開には独立承認した正式provider/証明書、実際の正の検証、鍵ローテーションと配布承認が必要。正式providerがPE署名を提供してもCMS署名機能を持つとは限らないため別確認。PR #50の配布生成と組み合わせる評価部品で、両者を本体の実アプリCIへ採用するのは次工程。新規コードMIT適用は別レビュー。
