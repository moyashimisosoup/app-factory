# Disposable runner; no trust enrollment or publication.
$ErrorActionPreference='Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') { throw 'Hosted fixture required' }
$root=Join-Path $env:RUNNER_TEMP 'af-local-payload'
$raw=Join-Path $root 'raw'
New-Item -ItemType Directory -Path $raw -Force | Out-Null
$profile=(Resolve-Path 'templates/windows-distribution/app-dist.example.json').Path
$p=Get-Content -LiteralPath $profile -Raw -Encoding UTF8 | ConvertFrom-Json
$cs=Join-Path $root 'sample.cs'
[IO.File]::WriteAllText($cs,'public class Sample { public static int Main() { return 0; } }')
$csc=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$exe=Join-Path $raw $p.exe
& $csc /nologo /target:exe "/out:$exe" $cs
if ($LASTEXITCODE -ne 0) { throw 'Compile failed' }
$original=(Get-FileHash -LiteralPath $exe).Hash
$plan=Join-Path $root 'reviewed.json'
[IO.File]::WriteAllText($plan,(@{app_id=$p.app_id;version=$p.version;files=@(@{name=$p.exe;sha256=$original})}|ConvertTo-Json -Depth 4),[Text.UTF8Encoding]::new($false))
$cert=& "$PSScriptRoot\New-AFLocalSigningCertificate.ps1" -Label 'AF payload fixture' -Years 1 -Confirm:$false
$out=Join-Path $root 'result'
$argsBuild=@{Profile=$profile;ProfileSha256=(Get-FileHash -LiteralPath $profile).Hash;BuildRoot=$raw;ReviewedHashes=$plan;ReviewedHashesSha256=(Get-FileHash -LiteralPath $plan).Hash;CertificateThumbprint=$cert.Thumbprint;OutputDirectory=$out;OwnReviewedBuild=$true}
& "$PSScriptRoot\Build-AFWindowsLocalPayload.ps1" @argsBuild -WhatIf
if (Test-Path -LiteralPath $out) { throw 'WhatIf modified output' }
$receipt=& "$PSScriptRoot\Build-AFWindowsLocalPayload.ps1" @argsBuild -Confirm:$false
$r=Get-Content -LiteralPath $receipt -Raw | ConvertFrom-Json
if ($r.production_eligible -ne $false -or $r.publication_authorized -ne $false -or !$r.cryptographic_signature_verified -or $r.files.Count -ne 3) { throw 'Invalid local payload receipt' }
foreach ($item in $r.files) {
    $file=Join-Path $out ('package\'+$item.name)
    if ((Get-FileHash -LiteralPath $file).Hash -ne $item.sha256 -or (Get-Item -LiteralPath $file).Length -ne $item.size) { throw 'Receipt mismatch' }
}
$manifest=Join-Path $out 'package\manifest.json'
$signature=Join-Path $out 'package\manifest.p7s'
$rejected=$false
try { & "$PSScriptRoot\verify_windows_manifest.ps1" -Manifest $manifest -Signature $signature -ExpectedSignerSha256 $r.manifest_signer_sha256 }
catch { if ($_.Exception.Message -notlike '*chain is not trusted*') { throw }; $rejected=$true }
if (!$rejected) { throw 'Untrusted evaluation CMS accepted' }
$changed=Join-Path $root 'changed.json'
[IO.File]::WriteAllText($changed,'{"changed":true}')
$rejected=$false
try { & "$PSScriptRoot\verify_windows_manifest.ps1" -Manifest $changed -Signature $signature -ExpectedSignerSha256 $r.manifest_signer_sha256 }
catch { if ($_.Exception.Message -notlike '*cryptographic signature verification failed*') { throw }; $rejected=$true }
if (!$rejected -or (Get-FileHash -LiteralPath $exe).Hash -ne $original) { throw 'Tampered manifest accepted or original modified' }
Write-Host 'Signed payload exact ZIP members + detached CMS / untrusted chain and tampering rejected / original retained PASS'
