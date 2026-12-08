# Existing app compatibility audit (candidate)

Scope: shared App Factory source, no changes to KOMU DESK/PDF Works, no execution of their released binaries, no app data, no private assets, no publication. Both apps have active development sessions. Preserve their original updater format and stable entry until a separately reviewed migration. The common inspection adapter is independently implemented from public documented package contracts; no third-party application code is copied.

Pinned observations 2026-12-08 JST:
- KOMU DESK APP-034 public v0.1.30-preview: fixed root EXE/DLL/runtimeconfig, ZIP + SHA256SUMS, Setup + separate checksum. [Release](https://github.com/yama-books/komu-desk/releases/tag/v0.1.30-preview). Reference implementation at public PR #39 and v0.1.30 branch HEAD 86d215d7b1dcf6a9b29e3f9b98ab3bd94bc061f8. Active development PRs remain untouched.
- PDF Works APP-005 public v5.0.8-preview: root PDFWorks.exe and _internal files, ZIP + SHA256SUMS, corresponding-source.json and SOURCE-AND-LICENSES.txt. [Release](https://github.com/moyashimisosoup/pdf-works/releases/tag/v5.0.8-preview). Existing AGPL-3.0-only obligations and corresponding source remain app-specific. Reference main observed 1770626c22b2316a48ad35d7c9d44d4949b8b02b.
- Exact asset size/digest recorded from GitHub API in templates/windows-distribution/existing-app-pins.json. These are same-origin integrity observations, not independently authenticated signer identity.

Compatibility layer intentionally supports underscore-prefixed resources and Unicode names while retaining path/link/case collision and size checks, each app's expected layout and private-material filename checks. Filenames alone cannot prove absence of personal data. Audit checks fixed release tag, exact metadata, actual downloaded bytes, checksums, ZIP CRC and required files, and installer PE magic or source notice presence. Never extracts or runs binaries. Source-notice presence is not proof of licensing completeness. Use dedicated isolated CI with no secrets. Not a production updater.

Next: run actual ordinary-user A→B update and data-preserving uninstall/reinstall in each app's own authorized test environment; integrate shared validation in app CI only after source rights and app owner review. No changes to active app branches or release workflow. No claim of actual installed-app acceptance from this audit.
