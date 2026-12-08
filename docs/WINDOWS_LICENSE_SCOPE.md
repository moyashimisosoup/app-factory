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
