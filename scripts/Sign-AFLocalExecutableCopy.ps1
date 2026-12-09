# Sign a reviewed OWN executable COPY only. No network, no new trust, no upload.
[CmdletBinding(SupportsShouldProcess=$true,ConfirmImpact='High')]
param(
    [Parameter(Mandatory=$true)][string]$InputFile,
    [Parameter(Mandatory=$true)][ValidatePattern('^[A-Fa-f0-9]{64}$')][string]$ExpectedSha256,
    [Parameter(Mandatory=$true)][ValidatePattern('^[A-Fa-f0-9]{40}$')][string]$CertificateThumbprint,
    [Parameter(Mandatory=$true)][string]$OutputFile,
    [Parameter(Mandatory=$true)][switch]$OwnReviewedArtifact
)
$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT') { throw 'Windows only' }
if (!$OwnReviewedArtifact) { throw 'Only sign your reviewed, self-owned application binary' }
function Assert-PlainPath([string]$Path) {
    $current = Get-Item -LiteralPath $Path -Force
    while ($null -ne $current) {
        if ($current.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Link or reparse point' }
        if ($current -is [IO.FileInfo]) { $current = $current.Directory } else { $current = $current.Parent }
    }
}
$inputItem=Get-Item -LiteralPath $InputFile -Force
if ($inputItem.PSIsContainer -or $inputItem.Extension -ne '.exe') { throw 'Only own EXE files are supported in the local evaluation' }
Assert-PlainPath $inputItem.FullName
$target=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputFile)
$target=[IO.Path]::GetFullPath($target)
$parent=[IO.Path]::GetDirectoryName($target)
if ([IO.Path]::GetExtension($target) -ne '.exe' -or $target -eq $inputItem.FullName -or (Test-Path -LiteralPath $target)) { throw 'Choose a distinct, non-existing EXE output path' }
if (!(Test-Path -LiteralPath $parent -PathType Container)) { throw 'Output folder must already exist' }
Assert-PlainPath $parent
$actual=(Get-FileHash -LiteralPath $inputItem.FullName -Algorithm SHA256).Hash
if ($actual -ne $ExpectedSha256) { throw 'Input hash does not match the independently reviewed source' }
if ((Get-AuthenticodeSignature -LiteralPath $inputItem.FullName).Status -ne 'NotSigned') { throw 'Do not replace an existing signature' }
$cert=Get-Item -LiteralPath "Cert:\CurrentUser\My\$CertificateThumbprint"
if (!$cert.HasPrivateKey -or $cert.Subject -ne $cert.Issuer -or $cert.FriendlyName -notlike 'AF-Windows local: *' -or $cert.NotBefore -gt (Get-Date) -or $cert.NotAfter -le (Get-Date)) { throw 'Choose a current local AF-Windows certificate' }
if ('1.3.6.1.5.5.7.3.3' -notin @($cert.EnhancedKeyUsageList | ForEach-Object { $_.ObjectId })) { throw 'Code signing usage missing' }
if (!$PSCmdlet.ShouldProcess($target,"Create signed local COPY of reviewed hash $actual using $($cert.Thumbprint)")) { return }
$temp=Join-Path $parent ('.af-local-sign-' + [guid]::NewGuid().ToString('N') + '.exe')
try {
    [IO.File]::Copy($inputItem.FullName,$temp,$false)
    if ((Get-FileHash -LiteralPath $temp -Algorithm SHA256).Hash -ne $ExpectedSha256) { throw 'Copied input hash changed' }
    $null=Set-AuthenticodeSignature -LiteralPath $temp -Certificate $cert -HashAlgorithm SHA256 -IncludeChain Signer
    $signature=Get-AuthenticodeSignature -LiteralPath $temp
    if (!$signature.SignerCertificate -or $signature.SignerCertificate.Thumbprint -ne $cert.Thumbprint -or $signature.Status -notin @('Valid','NotTrusted','UnknownError')) { throw "Signature verification failed: $($signature.Status)" }
    if ((Get-FileHash -LiteralPath $inputItem.FullName -Algorithm SHA256).Hash -ne $ExpectedSha256) { throw 'Original was changed externally' }
    Assert-PlainPath $parent
    if (Test-Path -LiteralPath $target) { throw 'Output appeared during signing; no overwrite' }
    [IO.File]::Move($temp,$target)
    [pscustomobject]@{
        Scope='LocalEvaluationOnly'
        InputSha256=$actual
        OutputSha256=(Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash
        Path=$target
        SignerThumbprint=$signature.SignerCertificate.Thumbprint
        WindowsStatus=[string]$signature.Status
        TrustVerified=($signature.Status -eq 'Valid')
        Timestamped=($null -ne $signature.TimeStamperCertificate)
        Redistribute=$false
    }
} finally {
    if (Test-Path -LiteralPath $temp -PathType Leaf) {
        Assert-PlainPath $temp
        [IO.File]::Delete($temp)
    }
}
