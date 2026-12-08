# Windows app adoption evidence (evaluation)
This offline checklist complements [kit acceptance](WINDOWS_KIT_ACCEPTANCE.md). It does not execute a deployment or verify the truth of evidence. Use one record per exact app commit, kit commit, version and artifact set. Do not reuse passed statuses for a changed candidate; start a fresh record. Store real records in the relevant app's authorized repository or private record system, never send private records to public App Factory CI.

## Usage
Run with Python 3.12 or later from the reviewed kit:
```text
python scripts/windows_adoption_evidence.py init APP_ID KIT_COMMIT APP_COMMIT VERSION unsigned-preview acceptance.json
python scripts/windows_adoption_evidence.py check acceptance.json
python scripts/windows_adoption_evidence.py check acceptance.json --require-complete
```
Replace uppercase placeholders with real stable app id, full immutable 40-character commit hashes and version. The init command refuses an existing file. Set artifact SHA256 values after final packaging; use pending (no evidence), passed or failed (with evidence). References are local record identifiers such as record:acceptance/physical-test or run:123456 (CI run ID in that app's repo). No URL, credentials, real data, logs or private repository name should be in shared public records. Evidence can include screenshots/test logs in the authorized evidence store, not in this record.

For signed-production (stable numeric version), the extra signer, authenticated manifest and provider approval gates are mandatory. The owner reviews the source rights, dependency/toolchain terms, exact artifacts, real non-admin physical test, migration compatibility and release scope. Independent review must confirm that evidence corresponds to the exact candidate; this script cannot infer that. Exit codes: 0 valid record (or complete with --require-complete), 1 incomplete with --require-complete, 2 malformed/inaccessible. Even a complete record returns release_authorized=false and evidence_independently_verified=false. Never use record_complete alone as a release trigger.

## Integration
- New Windows apps: use the existing distribution profile generator and add a fresh evidence record to the app-owned acceptance process.
- Existing Windows apps: keep GUID, paths and asset formats unchanged; attach independently verified compatibility evidence. No forced migration.
- Offline/private apps: use approved local transfer and keep evidence/artifacts in the private context.
- App Factory Basic: use only after rights, adoption and independent test approval.
- Existing test discovery runs test_windows_adoption_evidence.py on Ubuntu and Windows. Tests use fictional IDs and references only. No additional CI permissions or secrets.

## New-app onboarding and exact candidate checks
The planning generator optionally creates an empty acceptance record alongside its existing three files:
```text
python scripts/render_windows_profile.py PROFILE_JSON NEW_DIR --kit-commit KIT_COMMIT --app-commit APP_COMMIT
python scripts/windows_adoption_evidence.py check NEW_DIR/acceptance.json --expect-app-id APP_ID --expect-kit-commit KIT_COMMIT --expect-app-commit APP_COMMIT --expect-version VERSION --expect-target unsigned-preview --require-complete
```
Both commits must be supplied together. The generated record uses the profile's exact app ID, preview release label and signing policy; all gates begin pending. The original generator invocation remains unchanged. The five expected identity fields must be passed together and obtained independently from the reviewed candidate, not copied from the record being checked. A mismatch rejects the record even if all gates were marked passed. This is candidate identity checking, not automatic evidence verification. Generate the final record after the app commit is fixed; keep evidence records outside the source commit being attested to avoid self-reference. Changing the candidate requires a new record. The input record is bounded to 64 KiB.
