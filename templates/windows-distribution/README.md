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
