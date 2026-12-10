# Hosted fixture only; local certificate is intentionally not trusted or distributed.
$ErrorActionPreference='Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') { throw 'Hosted fixture required' }
$root=Join-Path $env:RUNNER_TEMP 'af-complete-local-recipe'
$png=Join-Path $root 'png'
New-Item -ItemType Directory -Path $png -Force | Out-Null
$ico=Join-Path $root 'sample.ico'
python scripts/create_signed_setup_icon_fixture.py $png $ico (Join-Path $root 'unused-profile.json')
if ($LASTEXITCODE -ne 0) { throw 'Icon fixture failed' }
$config=Join-Path $root 'fixed-policy.json'
$cfg=Get-Content -LiteralPath 'templates/windows-distribution/fixed-setup.example.json' -Raw -Encoding UTF8 | ConvertFrom-Json
$cert=& "$PSScriptRoot\New-AFLocalSigningCertificate.ps1" -Label 'AF complete recipe fixture' -Years 1 -Confirm:$false
$certificate=Get-Item -LiteralPath "Cert:\CurrentUser\My\$($cert.Thumbprint)"
$sha=[Security.Cryptography.SHA256]::Create()
try { $pin=[BitConverter]::ToString($sha.ComputeHash($certificate.RawData)).Replace('-','').ToLowerInvariant() } finally { $sha.Dispose() }
$cfg.pe_signer_sha256=$pin
$cfg.feed_policy.manifest_signer_sha256=$pin
[IO.File]::WriteAllText($config,($cfg|ConvertTo-Json -Depth 8),[Text.UTF8Encoding]::new($false))
$raw=Join-Path $root 'app-raw'
New-Item -ItemType Directory -Path $raw | Out-Null
$cs=Join-Path $root 'Sample.cs'
[IO.File]::WriteAllText($cs,'public class Sample { public static int Main() { return 0; } }')
$csc=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$appExe=Join-Path $raw $cfg.profile.exe
& $csc /nologo /target:exe "/win32icon:$ico" "/out:$appExe" $cs
if ($LASTEXITCODE -ne 0) { throw 'App fixture build failed' }
$plan=Join-Path $root 'reviewed.json'
[IO.File]::WriteAllText($plan,(@{app_id=$cfg.profile.app_id;version=$cfg.profile.version;files=@(@{name=$cfg.profile.exe;sha256=(Get-FileHash -LiteralPath $appExe).Hash})}|ConvertTo-Json -Depth 4),[Text.UTF8Encoding]::new($false))
$out=Join-Path $root 'result'
$argsBuild=@{Config=$config;ConfigSha256=(Get-FileHash -LiteralPath $config).Hash;Icon=$ico;IconSha256=(Get-FileHash -LiteralPath $ico).Hash;BuildRoot=$raw;ReviewedHashes=$plan;ReviewedHashesSha256=(Get-FileHash -LiteralPath $plan).Hash;WrapperGuid='bc8fcd91-157f-45f4-9140-a92436d34003';CertificateThumbprint=$cert.Thumbprint;OutputDirectory=$out;OwnReviewedBuild=$true}
& "$PSScriptRoot\Build-AFWindowsLocalDistribution.ps1" @argsBuild -WhatIf
if (Test-Path -LiteralPath $out) { throw 'WhatIf wrote output' }
$combined=& "$PSScriptRoot\Build-AFWindowsLocalDistribution.ps1" @argsBuild -Confirm:$false
$d=Get-Content -LiteralPath $combined -Raw | ConvertFrom-Json
if ($d.production_eligible -ne $false -or $d.publication_authorized -ne $false -or $d.artifacts.Count -ne 6) { throw 'Unexpected combined receipt' }
foreach ($item in $d.artifacts) {
    $file=Join-Path $out $item.path
    if ((Get-FileHash -LiteralPath $file).Hash -ne $item.sha256 -or (Get-Item -LiteralPath $file).Length -ne $item.size) { throw 'Combined receipt mismatch' }
}
$receipt=Join-Path $out 'setup\build-receipt.json'
$r=Get-Content -LiteralPath $receipt -Raw | ConvertFrom-Json
if ($r.production_eligible -ne $false -or $r.publication_authorized -ne $false -or $r.artifacts.Count -ne 3) { throw 'Invalid evaluation result' }
foreach ($item in $r.artifacts) {
    if ((Get-FileHash -LiteralPath $item.path).Hash -ne $item.sha256 -or (Get-AuthenticodeSignature -LiteralPath $item.path).SignerCertificate.Thumbprint -ne $cert.Thumbprint) { throw 'Final bytes or signer mismatch' }
    $allow=Join-Path $root ($item.role+'-allow.json')
    [IO.File]::WriteAllText($allow,('["'+$item.name+'"]'),[Text.UTF8Encoding]::new($false))
    $rejected=$false
    try { & "$PSScriptRoot\verify_windows_signatures.ps1" -Root (Split-Path -Parent $item.path) -Allowlist $allow -ExpectedSignerSha256 $r.signer_sha256 }
    catch { if ($_.Exception.Message -notlike '*Missing valid timestamped Authenticode signature*') { throw }; $rejected=$true }
    if (!$rejected) { throw 'Evaluation artifact passed formal trust gate' }
}
foreach ($role in @('controller','bootstrap')) {
    $item=$r.artifacts | Where-Object {$_.role -eq $role}
    $p=Start-Process -FilePath $item.path -ArgumentList '--smoke' -PassThru
    if (!$p.WaitForExit(60000)) { $p.Kill(); throw 'Signed smoke timeout' }
    if ($p.ExitCode -ne 0) { throw 'Signed smoke failed' }
}
Write-Host "Full local recipe: signed controller -> signed wrapper -> signed compact bootstrap, exact hashes, production rejection PASS; bootstrap bytes=$((($r.artifacts|Where-Object {$_.role -eq 'bootstrap'}).size))"

Write-Host 'One-command initial local distribution, common signer pin, exact six files PASS'
