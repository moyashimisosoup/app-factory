# Windows Distribution Kit 0.1.0-prototype

This is a fictional offline profile, not an installer or production updater. Replace all identifiers (especially GUID) for each app. Never include secrets or actual data. No license selection, signing, distribution or existing app migration is implied.

From App Factory root:
```
python scripts/windows_dist.py plan templates/windows-distribution/app-dist.example.json
python -m unittest discover -s scripts -p "test_windows_dist.py" -v
```

Copy the profile into a new app only after review. The plan prints three separate roots, stable registry and mutex identities, assets and required gates; it does not create folders. The inspector accepts only the fictional offline unsigned preview profile and exact numeric version, a separate manifest and ZIP. Example invocation:
```
python scripts/windows_dist.py inspect profile.json manifest.json sample-desktop-update.zip --current-version 0.1.0
```
Manifest keys: schema_version=1, app_id, architecture, channel, version (must match profile), filename (ZIP basename), size (bytes), sha256 (lowercase hex). Hash/CRC do not authenticate origin. No signing or installation authorization, no extraction/execution, no live API. Prototype restricts archive filenames to a conservative ASCII subset, max 512 MiB compressed/1 GiB expanded, x64 only, fixed local logical roots. It does not prove PE validity, filesystem race safety, actual rollback or actual installer behavior. The real adapter must verify publisher/signed manifest and revalidate immutable bytes before staging; legacy updater formats remain untouched.

## 初期化・試験
- python scripts/render_windows_profile.py templates/windows-distribution/app-dist.example.json <new-output-dir> : 独立した設定・配布計画・検収表を生成。既存ファイルを変更しない。
- python -m unittest discover -s scripts -p "test_windows*.py" -v : 配布契約・隔離した更新状態・生成器のオフライン検査。
- Hosted Windows CI: 架空EXEをコンパイルし、Inno評価用Setup、HKCU、リンク、削除・データ保全を確認。別試験で自作のA/B/C架空EXEのみを使って切替・復旧・失敗時の旧版保持を確認する。署名・実配布・実アプリの移行ではない。

## 更新ZIPの共通生成器（unsigned-previewのみ）
ビルド済み成果物ディレクトリと、同梱してよい相対ファイル名のJSON配列を明示する。例: ["Sample.exe","assets/icon.txt"]。python scripts/build_windows_package.py <profile.json> <build-root> <allowlist.json> <new-output-dir>。出力は既存ディレクトリやビルドツリー内を拒否。指定外のファイルを探索して取り込まない。秘密・個人データがないことを別途レビューする（禁止名検査で全ての秘密を判別できるわけではない）。成果物は app-id-update.zip と manifest.json。既存inspectと同じ検証を行う。ハッシュは真正性を証明せず、署名・正式配布・インストールを許可しない。既存アプリの更新形式は移行承認まで維持する。

For a complete evaluation lifecycle and per-app adoption, see [WINDOWS_KIT_ACCEPTANCE.md](../../docs/WINDOWS_KIT_ACCEPTANCE.md). The kit includes source and CI fixtures; no released Setup or signed production binary is distributed here.

## Source license
The original source templates listed in [Windows license scope](../../docs/WINDOWS_LICENSE_SCOPE.md) are MIT-licensed. Retain the full [MIT notice](../../LICENSES/AF-WINDOWS-MIT.txt) for copied or redistributed substantial portions. External tools, existing apps and dependencies retain their own terms. This does not approve production deployment.
