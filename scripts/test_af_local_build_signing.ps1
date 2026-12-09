# Disposable Windows runner only. No trust store enrollment or release.
$ErrorActionPreference='Stop'
$root=Join-Path $env:RUNNER_TEMP ('af-local-build-'+[guid]::NewGuid().ToString('N'))
$build=Join-Path $root 'build'
New-Item -ItemType Directory -Path $build -Force | Out-Null
$src=Join-Path $root 'Fixture.cs'
'public static class Fixture { public static int Main() { return 0; } }' | Set-Content -LiteralPath $src -Encoding ascii
$csc=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
foreach ($name in @('Fixture.exe','Setup.exe')) {
    & $csc /nologo /target:exe "/out:$build\$name" $src
    if ($LASTEXITCODE -ne 0) { throw 'Fixture compile failed' }
}
function SnapshotTrust {
    @('Cert:\CurrentUser\Root','Cert:\CurrentUser\TrustedPublisher','Cert:\LocalMachine\Root','Cert:\LocalMachine\TrustedPublisher') | ForEach-Object {
        $store=$_
        Get-ChildItem $store | ForEach-Object { "$store/$($_.Thumbprint)" }
    } | Sort-Object
}
$before=SnapshotTrust
$cert=& "$PSScriptRoot\New-AFLocalSigningCertificate.ps1" -Label 'AF build fixture' -Years 1 -Confirm:$false
$files=@('Fixture.exe','Setup.exe') | ForEach-Object { @{name=$_;sha256=(Get-FileHash -LiteralPath (Join-Path $build $_)).Hash} }
$plan=Join-Path $root 'reviewed.json'
$sign=Join-Path $PSScriptRoot 'Invoke-AFLocalBuildSigning.ps1'
function Write-Plan([string]$app,[string]$version,$entries) {
    @{app_id=$app;version=$version;files=@($entries)} | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $plan -Encoding utf8
}
function Invoke-Fixture([string]$app,[string]$version,[string]$dest,[switch]$whatif) {
    & $sign -AppId $app -Version $version -BuildRoot $build -ReviewedHashes $plan -CertificateThumbprint $cert.Thumbprint -OutputDirectory $dest -OwnReviewedBuild -Confirm:$false -WhatIf:$whatif
}
function Must-Reject([scriptblock]$call) {
    $failed=$false
    try { & $call | Out-Null } catch { $failed=$true }
    if (!$failed) { throw 'Expected rejection' }
}
$out=Join-Path $root 'ready'
Write-Plan 'sample-app' '1.0.0' @($files[0],@{name='Setup.exe';sha256=('0'*64)})
Must-Reject { Invoke-Fixture 'sample-app' '1.0.0' $out }
if (Test-Path $out) { throw 'Bad hash produced ready output' }
Write-Plan 'sample-app' '1.0.0' @($files[0],$files[0])
Must-Reject { Invoke-Fixture 'sample-app' '1.0.0' $out }
Write-Plan 'sample-app' '1.0.0' $files
Must-Reject { Invoke-Fixture 'other-app' '1.0.0' $out }
Invoke-Fixture 'sample-app' '1.0.0' $out -WhatIf | Out-Null
if (Test-Path $out) { throw 'WhatIf produced output' }
foreach ($pair in @(@('sample-app','1.0.0'),@('sample-app','1.0.1'),@('other-app','1.0.0'))) {
    $app=$pair[0];$version=$pair[1]
    Write-Plan $app $version $files
    $dest=Join-Path $root "$app-$version"
    $result=Invoke-Fixture $app $version $dest
    $receipt=Get-Content -LiteralPath $result.Receipt -Raw | ConvertFrom-Json
    if ($receipt.app_id -ne $app -or $receipt.version -ne $version -or $receipt.production_eligible -ne $false -or $receipt.publication_authorized -ne $false -or $receipt.files.Count -ne 2) { throw 'Invalid receipt' }
    foreach ($f in $receipt.files) {
        $path=Join-Path $dest $f.name
        $sig=Get-AuthenticodeSignature -LiteralPath $path
        if ($sig.SignerCertificate.Thumbprint -ne $cert.Thumbprint -or $f.trust_verified -or $f.output_sha256 -ne (Get-FileHash -LiteralPath $path).Hash) { throw 'Invalid signed copy' }
        if ((Get-FileHash -LiteralPath (Join-Path $build $f.name)).Hash -ne $f.input_sha256) { throw 'Original changed' }
    }
    Must-Reject { Invoke-Fixture $app $version $dest }
}
if (Compare-Object $before (SnapshotTrust)) { throw 'Trust store changed' }
Write-Host 'Local build signing: two EXEs, two app IDs, two versions, fail-closed receipt, original and trust store preservation PASS'
