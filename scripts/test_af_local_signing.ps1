# Isolated Windows runner, harmless fixture only; never install a trusted root.
$ErrorActionPreference='Stop'
Set-Location (Join-Path $PSScriptRoot '..')
function SnapshotTrust {
    @('Cert:\CurrentUser\Root','Cert:\CurrentUser\TrustedPublisher','Cert:\LocalMachine\Root','Cert:\LocalMachine\TrustedPublisher') | ForEach-Object {
        $store=$_
        Get-ChildItem $store | ForEach-Object { "$store/$($_.Thumbprint)" }
    } | Sort-Object
}
$before=SnapshotTrust
$work=Join-Path $env:RUNNER_TEMP ('af-signer-fixture-'+[guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory $work | Out-Null
$source=Join-Path $work 'fixture.cs'
$exe=Join-Path $work 'fixture.exe'
$dest=Join-Path $work 'fixture-local.exe'
'public static class Fixture { public static int Main() { return 0; } }' | Set-Content -LiteralPath $source -Encoding ascii
$csc=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
& $csc /nologo /target:exe /out:"$exe" $source
if ($LASTEXITCODE -ne 0) { throw 'Fixture compile failed' }
$hash=(Get-FileHash -LiteralPath $exe).Hash
$cert= & scripts/New-AFLocalSigningCertificate.ps1 -Label 'AF fixture local signing' -Years 1 -Confirm:$false
if (!$cert.Thumbprint -or $cert.TrustedAutomatically) { throw 'Certificate creation failed' }
$common=@{InputFile=$exe;CertificateThumbprint=$cert.Thumbprint;OutputFile=$dest;OwnReviewedArtifact=$true;Confirm=$false}
function MustReject([scriptblock]$Call) {
    $rejected=$false
    try { & $Call | Out-Null } catch { $rejected=$true }
    if (!$rejected) { throw 'Expected rejection' }
}
MustReject { & scripts/Sign-AFLocalExecutableCopy.ps1 @common -ExpectedSha256 ('0'*64) }
if (Test-Path $dest) { throw 'Wrong hash produced output' }
& scripts/Sign-AFLocalExecutableCopy.ps1 @common -ExpectedSha256 $hash -WhatIf
if (Test-Path $dest) { throw 'WhatIf produced output' }
$result= & scripts/Sign-AFLocalExecutableCopy.ps1 @common -ExpectedSha256 $hash
if ($result.SignerThumbprint -ne $cert.Thumbprint -or $result.TrustVerified -or $result.Redistribute -or !$result.OutputSha256 -or $result.OutputSha256 -eq $hash) { throw 'Invalid local signing result' }
if ((Get-FileHash -LiteralPath $exe).Hash -ne $hash) { throw 'Original changed' }
$afterHash=(Get-FileHash -LiteralPath $dest).Hash
MustReject { & scripts/Sign-AFLocalExecutableCopy.ps1 @common -ExpectedSha256 $hash }
if ((Get-FileHash -LiteralPath $dest).Hash -ne $afterHash) { throw 'Existing signed copy changed' }
if (Compare-Object $before (SnapshotTrust)) { throw 'Trust store changed' }
Write-Host "Local fixture signature present; trust not granted; original and existing signed copy preserved."
