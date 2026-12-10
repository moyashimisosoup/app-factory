# New-app local evaluation: one approved call for payload and Setup. No publish.
[CmdletBinding(SupportsShouldProcess=$true,ConfirmImpact='High')]
param(
    [Parameter(Mandatory=$true)][string]$Config,
    [Parameter(Mandatory=$true)][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$ConfigSha256,
    [Parameter(Mandatory=$true)][string]$Icon,
    [Parameter(Mandatory=$true)][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$IconSha256,
    [Parameter(Mandatory=$true)][string]$BuildRoot,
    [Parameter(Mandatory=$true)][string]$ReviewedHashes,
    [Parameter(Mandatory=$true)][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$ReviewedHashesSha256,
    [Parameter(Mandatory=$true)][string]$WrapperGuid,
    [Parameter(Mandatory=$true)][ValidatePattern('^[a-fA-F0-9]{40}$')][string]$CertificateThumbprint,
    [Parameter(Mandatory=$true)][string]$OutputDirectory,
    [Parameter(Mandatory=$true)][switch]$OwnReviewedBuild
)
$ErrorActionPreference='Stop'
if ($env:OS -ne 'Windows_NT' -or !$OwnReviewedBuild) { throw 'Approved Windows evaluation only' }
function Plain([string]$path,[bool]$directory) {
    $item=Get-Item -LiteralPath $path -Force
    if ($item.PSProvider.Name -ne 'FileSystem' -or $item.PSIsContainer -ne $directory) { throw 'Unexpected path' }
    $current=$item
    while ($null -ne $current) {
        if ($current.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Link or reparse point' }
        if ($current -is [IO.FileInfo]) { $current=$current.Directory } else { $current=$current.Parent }
    }
    return $item.FullName
}
function Hash([string]$path) { return (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() }
$c=Plain $Config $false
$i=Plain $Icon $false
$q=Plain $ReviewedHashes $false
$source=Plain $BuildRoot $true
if ((Hash $c) -ne $ConfigSha256 -or (Hash $i) -ne $IconSha256 -or (Hash $q) -ne $ReviewedHashesSha256) { throw 'Independent reviewed hash mismatch' }
foreach ($f in @($c,$q)) { if ((Get-Item -LiteralPath $f).Length -gt 65536) { throw 'Oversize metadata' } }
$out=[IO.Path]::GetFullPath($ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDirectory))
$null=Plain ([IO.Path]::GetDirectoryName($out)) $true
if ((Test-Path -LiteralPath $out) -or $out.Equals($source,[StringComparison]::OrdinalIgnoreCase) -or $out.StartsWith($source.TrimEnd('\')+'\',[StringComparison]::OrdinalIgnoreCase)) { throw 'Fresh output outside source required' }
$cert=Get-Item -LiteralPath "Cert:\CurrentUser\My\$CertificateThumbprint"
if (!$cert.HasPrivateKey -or $cert.Subject -ne $cert.Issuer -or $cert.FriendlyName -notlike 'AF-Windows local: *' -or $cert.NotBefore -gt (Get-Date) -or $cert.NotAfter -le (Get-Date)) { throw 'Select a current local evaluation certificate' }
if ('1.3.6.1.5.5.7.3.3' -notin @($cert.EnhancedKeyUsageList | ForEach-Object { $_.ObjectId })) { throw 'Code signing usage missing' }
$sha=[Security.Cryptography.SHA256]::Create()
try { $pin=[BitConverter]::ToString($sha.ComputeHash($cert.RawData)).Replace('-','').ToLowerInvariant() } finally { $sha.Dispose() }
$python=(Get-Command python -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
if (!$PSCmdlet.ShouldProcess($out,'Build both signed local evaluation distribution families; no publication')) { return }
New-Item -ItemType Directory -Path $out | Out-Null
$local=Join-Path $out 'fixed-policy.json'
$plan=Join-Path $out 'reviewed.json'
$ico=Join-Path $out 'app.ico'
[IO.File]::Copy($c,$local,$false)
[IO.File]::Copy($q,$plan,$false)
[IO.File]::Copy($i,$ico,$false)
if ((Hash $local) -ne $ConfigSha256 -or (Hash $plan) -ne $ReviewedHashesSha256 -or (Hash $ico) -ne $IconSha256) { throw 'Copied inputs changed' }
$profile=Join-Path $out 'app-dist.json'
$helper=Join-Path $PSScriptRoot 'windows_local_distribution.py'
& $python $helper prepare $local $pin $WrapperGuid $plan $source $profile
if ($LASTEXITCODE -ne 0) { throw 'New-app preflight failed' }
$pr=& "$PSScriptRoot\Build-AFWindowsLocalPayload.ps1" -Profile $profile -ProfileSha256 (Hash $profile) -BuildRoot $source -ReviewedHashes $plan -ReviewedHashesSha256 $ReviewedHashesSha256 -CertificateThumbprint $CertificateThumbprint -OutputDirectory (Join-Path $out 'payload') -OwnReviewedBuild -Confirm:$false
if (!(Test-Path -LiteralPath $pr -PathType Leaf)) { throw 'Payload incomplete' }
$sr=& "$PSScriptRoot\Build-AFWindowsLocalSetup.ps1" -Config $local -ConfigSha256 $ConfigSha256 -Icon $ico -IconSha256 $IconSha256 -WrapperGuid $WrapperGuid -CertificateThumbprint $CertificateThumbprint -OutputDirectory (Join-Path $out 'setup') -OwnReviewedBuild -Confirm:$false
if (!(Test-Path -LiteralPath $sr -PathType Leaf)) { throw 'Setup incomplete' }
& $python $helper collect $local $out
if ($LASTEXITCODE -ne 0) { throw 'Final cross-family verification failed' }
Write-Output (Join-Path $out 'distribution-receipt.json')
