# AF-Windows source licensing — scoped MIT grant

2026-12-08 JST. The repository owner has expressly authorized MIT licensing of the original Windows shared distribution foundation, subject to source-rights review. The copyright notice uses the repository owner's public GitHub handle. This is not a repository-wide license, an assignment of third-party rights, or a grant over any separate application. The full, unmodified MIT text is [LICENSES/AF-WINDOWS-MIT.txt](../LICENSES/AF-WINDOWS-MIT.txt). SPDX identifier: MIT.

## Exact scope

The following 37 paths contain the original kit material covered by this grant, as reviewed at App Factory commit `a3c305f207b3dd64a675352b46f4275344d65b3a`. No wildcard or automatic future-file grant. A subsequent addition or modification must preserve the applicable notices and review any newly introduced third-party material; update the scope explicitly before asserting that new material is covered. MIT rights already granted over original copies remain governed by the MIT text.

| Path | Reviewed original Git blob |
| --- | --- |
| `.github/actions/windows-legacy-audit/action.yml` | `f4afdccc7ded2ebb863075c4088f06455dddc7e2` |
| `.github/actions/windows-package/action.yml` | `fc52743b232248ad3605d7ba8b87d97607d3a2a9` |
| `.github/workflows/windows-existing-app-audit.yml` | `3f2b5b9ae54fca7f51b1d5b71506686e5d17e582` |
| `scripts/build_windows_package.py` | `32667774ecdb8c87f82feca1c1d17329db48250e` |
| `scripts/create_windows_legacy_fixture.py` | `f7ce537ce44a89da3b0009f34d5be5c9ba17c6a5` |
| `scripts/render_windows_installer.py` | `745ac06ac5cb5fcdb2c75f8390da7ed90b9e5222` |
| `scripts/render_windows_launcher.py` | `097c40e39ba7fd5b07a86b50ad7edc895a6f7124` |
| `scripts/render_windows_profile.py` | `1a2d50d14f11acf84dc5a4ed758b675730a1bc47` |
| `scripts/test_windows_adoption_evidence.py` | `e73a53e8f5e184d9171e57f7b9fee8dc5b34f847` |
| `scripts/test_windows_bootstrap.py` | `8e9d48e82be8ff2797f714dc762c0786cf8a1760` |
| `scripts/test_windows_dist.py` | `3375f8055e730971d5b4b4488c38ebd7e0ce11ca` |
| `scripts/test_windows_installer.py` | `ffaab2c383af33f1b6bd54de6bbb7d9daa4d60f7` |
| `scripts/test_windows_legacy_audit.py` | `54f4ef1a04a2fc4fd56614f7aa3a4787f76bc9e5` |
| `scripts/test_windows_lifecycle.py` | `bcb6347a4c6ab7f3cfe4efa94af860532aeea9a0` |
| `scripts/test_windows_package.py` | `5a1b4366375b773e700d5281ae07342e1c7cb00e` |
| `scripts/test_windows_profile.py` | `9e7931b3c7a5fb9f06686633af18485887eb4c1a` |
| `scripts/test_windows_public_feed.py` | `952b98759a07c87789672ce675817895a10626c9` |
| `scripts/test_windows_update_core.py` | `d9ffc88133b8a3506ae209b1426da8d7973cc2bf` |
| `scripts/verify_windows_fixture.ps1` | `e5ffd48f4ca5e648f5e6c55164ae6a2fc3e98f69` |
| `scripts/verify_windows_installed_worker.py` | `27c3a5210ffa726cffb5688503218f0648d99357` |
| `scripts/verify_windows_manifest.ps1` | `7d8bd46dfb932ecf71fbcd379d795a52018215a2` |
| `scripts/verify_windows_manifest_fixture.ps1` | `5816672d73af7fecc521322be554c4fa43f7094c` |
| `scripts/verify_windows_signatures.ps1` | `84b167c65a09ab2639b82d80f124b523acdbf42e` |
| `scripts/verify_windows_update_fixture.py` | `8c2a643841aa84f917b9d6fa2433e8ede0ecce9f` |
| `scripts/verify_windows_worker_fixture.py` | `a617a158510bf9299482332df9a80d50c478052c` |
| `scripts/windows_adoption_evidence.py` | `c294f32d770b3689343a33a561319c970dbe0768` |
| `scripts/windows_dist.py` | `abfb097fda4c6d99f031cb52712559dd3afd6eaa` |
| `scripts/windows_legacy_audit.py` | `5225d70bd0f7978ae3d599269d860d050e17ed1b` |
| `scripts/windows_lifecycle.py` | `48b5cfe12b44685a3989fc4c06658f47cd59c091` |
| `scripts/windows_public_feed.py` | `b8585a6bb6f2dd801eed5595033c82c61a571ea5` |
| `scripts/windows_update_core.py` | `fa95325c78c58568d17d48856c5a83b35f6f810d` |
| `scripts/windows_update_worker.py` | `1623e0f2f51a777c0a8877245c5ca490d535752d` |
| `templates/windows-distribution/app-dist.example.json` | `67c2d685cbbab4c75c81ffef5caa7d27cb8d79c9` |
| `templates/windows-distribution/existing-app-pins.json` | `47b4f4e0852208942550e3d1a87e914459c04ea9` |
| `templates/windows-distribution/fixture.iss.tpl` | `12d82df8318b761e796033fe8b8ffcc8dd61aa28` |
| `templates/windows-distribution/public-feed.example.json` | `2a84d99cc0757a38736d701f013e69324b67516b` |
| `templates/windows-distribution/stable-launcher.cs.tpl` | `4d55841cb0ae3929669a397be95f923ecf1b8e9c` |

## Provenance review and limits

- Repository history: shared foundation PR #28, per-candidate evidence PR #31, independently implemented existing-package audit PR #30 and operational documentation PR #32. Review of current source headers, imports, attribution/license references and recorded development history found no indicated vendored third-party application source in the listed files. Legacy contract audit is independently implemented from public package layout/checksum facts; it does not copy app source or bundle downloaded assets.
- Scope is limited to original contributions for which the owner has authority. Repository history and source inspection are not an independent legal chain-of-title audit or exhaustive code-similarity search. If conflicting attribution or external material is identified, preserve the upstream license and pause distribution of the disputed material pending review.
- The general App Factory repo-creation engine, generic workflows and operating documents, separate apps (including existing OSS and Private apps), their data, assets, licenses and third-party binaries are not relicensed. No root LICENSE file implying a repository-wide grant. GitHub's repository-level license detection may still report null; this scoped grant is intentional.
- External software and services remain separate: Inno Setup, Python, PyInstaller, .NET/C# compiler/runtime, PowerShell, Windows, GitHub Actions and any dependencies or bundled runtimes retain their own terms. No signing keys, credentials, third-party artifacts, trademarks or actual user data are granted. No purchases, subscriptions or license changes outside the listed source.
- MIT permits reuse in open or closed source applications, including Basic, but retain the copyright and full permission notice in all copies/substantial portions (including redistributed binaries containing the kit). Preserve third-party notices and any existing app-specific source-offer obligations. Review actual installer toolchain terms and package contents, lock dependencies and record SBOM/NOTICE before production. Do not imply the kit's MIT grant authorizes use of third-party services.
- No code signing provider, installer purchase, individual app migration, release or publication is authorized by this license decision. The kit remains an evaluation baseline; physical standard-user tests and production trust/compatibility gates remain separate.

References: https://opensource.org/license/mit ; https://jrsoftware.org/inno-setup/purchase/terms ; https://pyinstaller.org/en/stable/license.html .

## Reviewed maintenance revision (2026-12-08 JST)
The owner-authorized original AF-Windows source grant is maintained for these two updated files. The changes are public release metadata and an original CI pin-reader; no new third-party code, binary or license text is incorporated. Prior original copies retain their MIT rights. Reviewed source commit `b3899b0dff50854866bf51b9a8203a1c2274a22c`:

| Path | Updated Git blob |
| --- | --- |
| `templates/windows-distribution/existing-app-pins.json` | `96da758e287496fd55fcbc94739ffd21080c4014` |
| `.github/workflows/windows-existing-app-audit.yml` | `4222da97070a90b8fd1f75259edf31107ee5fcb1` |

## Owner-authorized extension (2026-12-11 JST)

The owner expressly approved additional scoped MIT coverage of the 51 entries in WINDOWS_RIGHTS_REVIEW_INVENTORY.md, limited to original contributions for which the owner holds rights. The exact current source blobs below were checked against commit `2e2b5631c367dabf07cc6eb50e43ade84f3a62d6`. All 51 matched. Source-text attribution screening was recorded in issue #36; this is not a legal chain-of-title or exhaustive similarity audit. The unmodified MIT notice continues to apply. Earlier granted revisions retain their rights. No grant over third-party code, separate apps, tools, other Factory source, operating documents, future changes, or generated binaries' third-party components. No paid contract, provider registration or production release authorized. Basic may synchronize the reviewed subset and test it.

| Path | Approved Git blob |
| --- | --- |
| `.github/workflows/af-windows-local-payload.yml` | `e687166b2143303fba752b0f25c2a95215fd5e9b` |
| `.github/workflows/af-windows-local-signing.yml` | `99ffabdf190b77040f4f49e1d226083dd8451a13` |
| `scripts/Build-AFWindowsLocalDistribution.ps1` | `1c21b9e4dff6ebe46f1d4efdc4a1d4b0a8a1da78` |
| `scripts/Build-AFWindowsLocalPayload.ps1` | `a86601cd7ad4555862dcd7a7a11584da47eae315` |
| `scripts/Build-AFWindowsLocalSetup.ps1` | `b6ef14050e1fea6fc4d642d66be209ca68957d04` |
| `scripts/Invoke-AFLocalBuildSigning.ps1` | `55c20290e931514c1a9e610c6c6d1e52670df2f2` |
| `scripts/New-AFLocalSigningCertificate.ps1` | `02def974103ea875b18eb535b7ffa27f723579d7` |
| `scripts/Sign-AFLocalExecutableCopy.ps1` | `9de625f4b5fe3fb419b0a4e869329276173c5bcf` |
| `scripts/Start-AFLocalSigner.ps1` | `026660f4f8738940e05ee0e114001d4153d2eaf9` |
| `scripts/create_signed_setup_icon_fixture.py` | `6c93a9315791d05132e8dacc05a5565c76e6c0f1` |
| `scripts/derive_windows_bootstrap_policy.py` | `38cf054ca8e0daca2d5e0a766de8876d69aa85e2` |
| `scripts/render_windows_bootstrap.py` | `0b8f70105200e14110f21bdfdd4d8fd54358f02c` |
| `scripts/render_windows_fixed_setup.py` | `e9e30fbb1d24ba6976359d9b0dbf6b28eb2d1853` |
| `scripts/render_windows_registration.py` | `cdb56cd7cbc9f784d6c67432cb8fb828ca0203dd` |
| `scripts/test_af_local_build_signing.ps1` | `13c7300abcd1e1b4c5f338b6a7e9c103ce5237da` |
| `scripts/test_af_local_signing.ps1` | `1f94316f0d0e4fb7b15a0a5cb6ee5c9d2e6847a2` |
| `scripts/test_windows_bootstrap_render.py` | `f118fabf99c6a2f860dac3e10ebee55a0f9e864a` |
| `scripts/test_windows_build_recipe.py` | `63e1e5d15e65ea15ed7bc73544d0c4f72d086d3f` |
| `scripts/test_windows_fixed_setup.py` | `8bcc254c16f6985f6f6d6fa348fc5386b4bfb982` |
| `scripts/test_windows_icon_pack.py` | `dbe9222146f93b1c0936b80b2ab062c2698bc966` |
| `scripts/test_windows_in_app_update.py` | `65a0a71c0f40d76458dd05b0168152b9f45e2c01` |
| `scripts/test_windows_local_distribution.py` | `f1f12291cd3a5716272ee63551696d7ef0c115aa` |
| `scripts/test_windows_online_install.py` | `941c3a7305c6d232b11781909a0c1103ccca0afb` |
| `scripts/test_windows_online_prepare.py` | `69028c72b374ebee5e12aab8806438e4e79c70c3` |
| `scripts/test_windows_registration.py` | `3ab299a008f376453ead341681be3b6c37a5b885` |
| `scripts/test_windows_release_review.py` | `46184c57231ff9eaa496c47043a1d6cca6962d54` |
| `scripts/test_windows_setup_progress.py` | `41f7db6a3f72026c6ef361111de0fc7d44a6047b` |
| `scripts/test_windows_signed_feed.py` | `a1f30dee3d58891e98a26e033068e1ca130638aa` |
| `scripts/verify_windows_builtin_gates_fixture.py` | `edf665280d61910bd52bd0fda5cecc5bd9ef8e58` |
| `scripts/verify_windows_complete_recipe_fixture.ps1` | `bc1508e2a3a2bd4d869eadfd5b8b32b9f33f6031` |
| `scripts/verify_windows_local_payload_fixture.ps1` | `187ecbfa2206385a3798a6fe86b87e0cc0cb68d0` |
| `scripts/verify_windows_registration_fixture.ps1` | `7767766a5bc4a19a5d837471973ee309f6182d0b` |
| `scripts/verify_windows_signed_setup_fixture.ps1` | `60d7551f1adcdd7b8850216478bb8d9392592cbe` |
| `scripts/verify_windows_small_bootstrap_fixture.ps1` | `e21d319510593195b8ef42eba26742dd006d7550` |
| `scripts/windows_fixed_setup.py` | `bd47b37ba8ea6ae1ca9837e852e0c3495e04ec6e` |
| `scripts/windows_icon_pack.py` | `a4e876787307999c0103da8aa06b352bb8ef26ff` |
| `scripts/windows_local_distribution.py` | `8ca544fb4b44100b70c555ed7adfa26f2f5205c0` |
| `scripts/windows_local_payload_checks.py` | `bbe1e6bdc88416488343217b92e5c53edfbc84df` |
| `scripts/windows_online_install.py` | `ff96fb0558854aeff5153ec578cb91868b5b8e78` |
| `scripts/windows_online_prepare.py` | `a06c98205cf6f5c582c01976265d8fe060f2a903` |
| `scripts/windows_online_setup_ui.py` | `e2560056e935a2e0334129ebfe7e115cf0f9af18` |
| `scripts/windows_release_review.py` | `b09eb2785522d6b3f129914a9cf3a2443ab7142d` |
| `scripts/windows_signed_feed.py` | `2b24e2a26bbaae149699893dba1e23b1cd338fe1` |
| `scripts/windows_verifier_runtime.py` | `3606b54953aa28277a058f3916f6be9cc12161ef` |
| `templates/windows-distribution/fixed-setup.example.json` | `4423232840e7382fe74bde65fc1dc8436dfe33b4` |
| `templates/windows-distribution/small-bootstrap.cs.tpl` | `23e3b08b197baf748296d0cea1dd9ce912815f71` |
| `scripts/verify_windows_manifest.ps1` | `866826f243adf78ce57eaa5d2fa362dcf1acd150` |
| `scripts/verify_windows_manifest_fixture.ps1` | `048d6583cab2d3446b3283ea09e5ea57f5b0230c` |
| `scripts/verify_windows_signatures.ps1` | `a5e09aa28062f5855faffe00d203c80fc09bfd3e` |
| `scripts/windows_public_feed.py` | `9f5344a1c6330a86900c52fa274ca8724765dd96` |
| `templates/windows-distribution/fixture.iss.tpl` | `5f479c2ae7e15a89ad2422d5557a9cb92166e82a` |
