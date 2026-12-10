# Hosted fixture only; local certificate is intentionally not trusted or distributed.
$ErrorActionPreference='Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') { throw 'Hosted fixture required' }
$root=Join-Path $env:RUNNER_TEMP 'af-complete-local-recipe'
$png=Join-Path $root 'png'
New-Item -ItemType Directory -Path $png -Force | Out-Null
$ico=Join-Path $root 'sample.ico'
python scripts/create_signed_setup_icon_fixture.py $png $ico (Join-Path $root 'unused-profile.json')
if ($LASTEXITCODE -ne 0) { throw 'Icon fixture failed' }
$config=(Resolve-Path 'templates/windows-distribution/fixed-setup.example.json').Path
$cert=& "$PSScriptRoot\New-AFLocalSigningCertificate.ps1" -Label 'AF complete recipe fixture' -Years 1 -Confirm:$false
$out=Join-Path $root 'result'
$receipt=& "$PSScriptRoot\Build-AFWindowsLocalSetup.ps1" -Config $config -ConfigSha256 (Get-FileHash -LiteralPath $config).Hash -Icon $ico -IconSha256 (Get-FileHash -LiteralPath $ico).Hash -WrapperGuid 'bc8fcd91-157f-45f4-9140-a92436d34003' -CertificateThumbprint $cert.Thumbprint -OutputDirectory $out -OwnReviewedBuild -Confirm:$false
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
