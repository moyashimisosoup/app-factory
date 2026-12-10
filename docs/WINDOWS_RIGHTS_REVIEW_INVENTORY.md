# AF-Windows 後続ソース権利確認台帳（許諾候補・未承認）

固定対象commit `f1fafe287d9330d5ba454ea4d9f81cdd7917c12e`。既存の限定MIT付与基準 `a3c305f207b3dd64a675352b46f4275344d65b3a` との差分と、[現行許諾範囲](WINDOWS_LICENSE_SCOPE.md) の列挙・追補blobを照合した機械的な差分台帳。**これ自体は出所の法的確認、MIT付与、正式再配布の承認ではない。** 既に許諾された旧版の権利は変更しない。現行共通ビルドを別アプリ・Basicへコピーする前に、個別の出所と権利者の承認を得て明示範囲を更新する。

対象: Windows専用コード・テスト・テンプレート・専用workflowの後続差分。一般Factory運用コード・汎用CI・Web・文書は別範囲。第三者ライブラリ、画像、ビルドツールと生成済みバイナリの許諾ではない。

## 新規列挙候補（46件）

| Path | Candidate Git blob | Change |
| --- | --- | --- |
| `.github/workflows/af-windows-local-payload.yml` | `e687166b2143303fba752b0f25c2a95215fd5e9b` | added |
| `.github/workflows/af-windows-local-signing.yml` | `99ffabdf190b77040f4f49e1d226083dd8451a13` | added |
| `scripts/Build-AFWindowsLocalDistribution.ps1` | `1c21b9e4dff6ebe46f1d4efdc4a1d4b0a8a1da78` | added |
| `scripts/Build-AFWindowsLocalPayload.ps1` | `a86601cd7ad4555862dcd7a7a11584da47eae315` | added |
| `scripts/Build-AFWindowsLocalSetup.ps1` | `b6ef14050e1fea6fc4d642d66be209ca68957d04` | added |
| `scripts/Invoke-AFLocalBuildSigning.ps1` | `55c20290e931514c1a9e610c6c6d1e52670df2f2` | added |
| `scripts/New-AFLocalSigningCertificate.ps1` | `02def974103ea875b18eb535b7ffa27f723579d7` | added |
| `scripts/Sign-AFLocalExecutableCopy.ps1` | `9de625f4b5fe3fb419b0a4e869329276173c5bcf` | added |
| `scripts/Start-AFLocalSigner.ps1` | `026660f4f8738940e05ee0e114001d4153d2eaf9` | added |
| `scripts/create_signed_setup_icon_fixture.py` | `6c93a9315791d05132e8dacc05a5565c76e6c0f1` | added |
| `scripts/derive_windows_bootstrap_policy.py` | `38cf054ca8e0daca2d5e0a766de8876d69aa85e2` | added |
| `scripts/render_windows_bootstrap.py` | `0b8f70105200e14110f21bdfdd4d8fd54358f02c` | added |
| `scripts/render_windows_fixed_setup.py` | `e9e30fbb1d24ba6976359d9b0dbf6b28eb2d1853` | added |
| `scripts/render_windows_registration.py` | `cdb56cd7cbc9f784d6c67432cb8fb828ca0203dd` | added |
| `scripts/test_af_local_build_signing.ps1` | `13c7300abcd1e1b4c5f338b6a7e9c103ce5237da` | added |
| `scripts/test_af_local_signing.ps1` | `1f94316f0d0e4fb7b15a0a5cb6ee5c9d2e6847a2` | added |
| `scripts/test_windows_bootstrap_render.py` | `f118fabf99c6a2f860dac3e10ebee55a0f9e864a` | added |
| `scripts/test_windows_build_recipe.py` | `63e1e5d15e65ea15ed7bc73544d0c4f72d086d3f` | added |
| `scripts/test_windows_fixed_setup.py` | `8bcc254c16f6985f6f6d6fa348fc5386b4bfb982` | added |
| `scripts/test_windows_icon_pack.py` | `dbe9222146f93b1c0936b80b2ab062c2698bc966` | added |
| `scripts/test_windows_in_app_update.py` | `65a0a71c0f40d76458dd05b0168152b9f45e2c01` | added |
| `scripts/test_windows_local_distribution.py` | `f1f12291cd3a5716272ee63551696d7ef0c115aa` | added |
| `scripts/test_windows_online_install.py` | `941c3a7305c6d232b11781909a0c1103ccca0afb` | added |
| `scripts/test_windows_online_prepare.py` | `69028c72b374ebee5e12aab8806438e4e79c70c3` | added |
| `scripts/test_windows_registration.py` | `3ab299a008f376453ead341681be3b6c37a5b885` | added |
| `scripts/test_windows_release_review.py` | `46184c57231ff9eaa496c47043a1d6cca6962d54` | added |
| `scripts/test_windows_setup_progress.py` | `41f7db6a3f72026c6ef361111de0fc7d44a6047b` | added |
| `scripts/test_windows_signed_feed.py` | `a1f30dee3d58891e98a26e033068e1ca130638aa` | added |
| `scripts/verify_windows_builtin_gates_fixture.py` | `edf665280d61910bd52bd0fda5cecc5bd9ef8e58` | added |
| `scripts/verify_windows_complete_recipe_fixture.ps1` | `bc1508e2a3a2bd4d869eadfd5b8b32b9f33f6031` | added |
| `scripts/verify_windows_local_payload_fixture.ps1` | `187ecbfa2206385a3798a6fe86b87e0cc0cb68d0` | added |
| `scripts/verify_windows_registration_fixture.ps1` | `7767766a5bc4a19a5d837471973ee309f6182d0b` | added |
| `scripts/verify_windows_signed_setup_fixture.ps1` | `60d7551f1adcdd7b8850216478bb8d9392592cbe` | added |
| `scripts/verify_windows_small_bootstrap_fixture.ps1` | `e21d319510593195b8ef42eba26742dd006d7550` | added |
| `scripts/windows_fixed_setup.py` | `bd47b37ba8ea6ae1ca9837e852e0c3495e04ec6e` | added |
| `scripts/windows_icon_pack.py` | `a4e876787307999c0103da8aa06b352bb8ef26ff` | added |
| `scripts/windows_local_distribution.py` | `8ca544fb4b44100b70c555ed7adfa26f2f5205c0` | added |
| `scripts/windows_local_payload_checks.py` | `bbe1e6bdc88416488343217b92e5c53edfbc84df` | added |
| `scripts/windows_online_install.py` | `ff96fb0558854aeff5153ec578cb91868b5b8e78` | added |
| `scripts/windows_online_prepare.py` | `a06c98205cf6f5c582c01976265d8fe060f2a903` | added |
| `scripts/windows_online_setup_ui.py` | `e2560056e935a2e0334129ebfe7e115cf0f9af18` | added |
| `scripts/windows_release_review.py` | `b09eb2785522d6b3f129914a9cf3a2443ab7142d` | added |
| `scripts/windows_signed_feed.py` | `2b24e2a26bbaae149699893dba1e23b1cd338fe1` | added |
| `scripts/windows_verifier_runtime.py` | `3606b54953aa28277a058f3916f6be9cc12161ef` | added |
| `templates/windows-distribution/fixed-setup.example.json` | `4423232840e7382fe74bde65fc1dc8436dfe33b4` | added |
| `templates/windows-distribution/small-bootstrap.cs.tpl` | `23e3b08b197baf748296d0cea1dd9ce912815f71` | added |

## 既存対象の更新候補（5件）

| Path | Candidate Git blob | Change |
| --- | --- | --- |
| `scripts/verify_windows_manifest.ps1` | `866826f243adf78ce57eaa5d2fa362dcf1acd150` | modified |
| `scripts/verify_windows_manifest_fixture.ps1` | `048d6583cab2d3446b3283ea09e5ea57f5b0230c` | modified |
| `scripts/verify_windows_signatures.ps1` | `a5e09aa28062f5855faffe00d203c80fc09bfd3e` | modified |
| `scripts/windows_public_feed.py` | `9f5344a1c6330a86900c52fa274ca8724765dd96` | modified |
| `templates/windows-distribution/fixture.iss.tpl` | `5f479c2ae7e15a89ad2422d5557a9cb92166e82a` | modified |

## オーナー承認前のチェック

- 各差分の自作/第三者由来、外部素材・コピー・既存アプリからの取り込みの有無をレビュー。PDF Worksなど別RepoのAGPLコード・素材をMITとして扱わない。
- 追加候補を採用する場合は上記固定blob（最終mainが異なるときは再照合）と対象を明示し、限定MIT本文/著作権通知を維持。Factory全体への許諾にはしない。
- 実ビルドのInno Setup、Python、PyInstaller、.NET、PowerShell、OS、依存物・素材は別途規約/ライセンスとSBOM/NOTICEを確認。
- 未レビュー対象は既存の限定MIT適用済みと報告しない。新規許諾・商用ツール購入・外部契約・配布・実アプリ移行は別承認。
- 比較後に追加されるコードは自動的にこの候補一覧や許諾へ含まれない。許諾範囲を更新する際は最新対象commitとblobを再照合。

差分一覧作成元: https://github.com/moyashimisosoup/app-factory/compare/a3c305f207b3dd64a675352b46f4275344d65b3a...f1fafe287d9330d5ba454ea4d9f81cdd7917c12e

## 2026-12-11 owner decision

The owner has expressly authorized scoped MIT for the original rights-held contributions in the 51 exact blobs above, and Basic synchronization and CI within that scope. The active grant is recorded in [WINDOWS_LICENSE_SCOPE.md](WINDOWS_LICENSE_SCOPE.md). The historical candidate wording above is retained for the review trail. No paid services or blanket license expansion. Exact blob match at `2e2b5631c367dabf07cc6eb50e43ade84f3a62d6` confirmed; no third-party rights or production distribution approval implied.
