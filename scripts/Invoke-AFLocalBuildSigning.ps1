# Local build signing adapter: explicit reviewed EXEs only; no publication.
[CmdletBinding(SupportsShouldProcess=$true,ConfirmImpact='High')]
param(
    [Parameter(Mandatory=$true)][ValidatePattern('^[a-z][a-z0-9-]{2,48}[a-z0-9]$')][string]$AppId,
    [Parameter(Mandatory=$true)][ValidatePattern('^(0|[1-9][0-9]{0,4})\.(0|[1-9][0-9]{0,4})\.(0|[1-9][0-9]{0,4})$')][string]$Version,
    [Parameter(Mandatory=$true)][string]$BuildRoot,
    [Parameter(Mandatory=$true)][string]$ReviewedHashes,
    [Parameter(Mandatory=$true)][ValidatePattern('^[A-Fa-f0-9]{40}$')][string]$CertificateThumbprint,
    [Parameter(Mandatory=$true)][string]$OutputDirectory,
    [Parameter(Mandatory=$true)][switch]$OwnReviewedBuild
)
$ErrorActionPreference='Stop'
if ($env:OS -ne 'Windows_NT') { throw 'Windows only' }
if (!$OwnReviewedBuild) { throw 'Reviewed self-owned build required' }
if (@($Version.Split('.') | Where-Object { [int]$_ -gt 65535 }).Count) { throw 'Invalid numeric version' }

function Assert-Plain([string]$path,[bool]$directory) {
    $item=Get-Item -LiteralPath $path -Force
    if ($item.PSIsContainer -ne $directory -or $item.PSProvider.Name -ne 'FileSystem') { throw 'Unexpected path type' }
    $current=$item
    while ($null -ne $current) {
        if ($current.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Link or reparse point' }
        if ($current -is [IO.FileInfo]) { $current=$current.Directory } else { $current=$current.Parent }
    }
    return $item
}
$root=(Assert-Plain $BuildRoot $true).FullName
$manifest=(Assert-Plain $ReviewedHashes $false)
if ($manifest.Length -gt 65536) { throw 'Reviewed hash manifest too large' }
$out=[IO.Path]::GetFullPath($ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDirectory))
$parent=(Assert-Plain ([IO.Path]::GetDirectoryName($out)) $true).FullName
$prefix=$root.TrimEnd('\')+'\'
if ($out.Equals($root,[StringComparison]::OrdinalIgnoreCase) -or $out.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase) -or (Test-Path -LiteralPath $out)) { throw 'Output must be a new directory outside the build tree' }
$plan=Get-Content -LiteralPath $manifest.FullName -Raw | ConvertFrom-Json
if ($null -eq $plan -or @($plan.PSObject.Properties.Name).Count -ne 3 -or $plan.app_id -cne $AppId -or $plan.version -cne $Version -or $plan.files -isnot [array] -or $plan.files.Count -lt 1 -or $plan.files.Count -gt 100) { throw 'Invalid reviewed build identity or file list' }
$seen=[Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
$entries=@()
foreach ($f in $plan.files) {
    if ($null -eq $f -or @($f.PSObject.Properties.Name).Count -ne 2 -or $f.name -isnot [string] -or $f.name -notmatch '^[A-Za-z0-9][A-Za-z0-9 ._()-]{0,115}\.exe$' -or $f.name -match '^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:[ .]|$)' -or $f.sha256 -isnot [string] -or $f.sha256 -notmatch '^[A-Fa-f0-9]{64}$' -or !$seen.Add($f.name)) { throw 'Invalid or duplicate signing entry' }
    $item=Assert-Plain (Join-Path $root $f.name) $false
    if ($item.Length -gt 250MB -or $item.Length -lt 64) { throw 'Unsupported executable size' }
    if ((Get-FileHash -LiteralPath $item.FullName -Algorithm SHA256).Hash -ne $f.sha256) { throw 'Reviewed build hash mismatch' }
    if ((Get-AuthenticodeSignature -LiteralPath $item.FullName).Status -ne 'NotSigned') { throw 'Existing signature must not be replaced' }
    $entries+= [pscustomobject]@{Name=$f.name;Sha=$f.sha256;Path=$item.FullName}
}
if (!$PSCmdlet.ShouldProcess($out,"Sign $($entries.Count) reviewed EXE copies for $AppId $Version using local evaluation certificate")) { return }
# Stage sibling directory; final path is not visible until ALL signatures and receipt succeed.
# A failure may retain the isolated .af-sign-stage-* directory for diagnosis, never a ready result.
$stage=Join-Path $parent ('.af-sign-stage-'+[guid]::NewGuid().ToString('N'))
[IO.Directory]::CreateDirectory($stage) | Out-Null
$records=@()
foreach ($entry in $entries) {
    $dest=Join-Path $stage $entry.Name
    $result=& (Join-Path $PSScriptRoot 'Sign-AFLocalExecutableCopy.ps1') -InputFile $entry.Path -ExpectedSha256 $entry.Sha -CertificateThumbprint $CertificateThumbprint -OutputFile $dest -OwnReviewedArtifact -Confirm:$false
    if (!$result -or $result.Scope -ne 'LocalEvaluationOnly' -or $result.Redistribute -or $result.SignerThumbprint -ne $CertificateThumbprint -or (Get-FileHash -LiteralPath $dest -Algorithm SHA256).Hash -ne $result.OutputSha256) { throw 'Local signing result verification failed' }
    $records+= [pscustomobject]@{name=$entry.Name;input_sha256=$entry.Sha.ToLowerInvariant();output_sha256=$result.OutputSha256.ToLowerInvariant();windows_status=$result.WindowsStatus;trust_verified=$result.TrustVerified;timestamped=$result.Timestamped}
}
foreach ($entry in $entries) {
    if ((Get-FileHash -LiteralPath $entry.Path -Algorithm SHA256).Hash -ne $entry.Sha) { throw 'Original build changed during signing' }
}
$receipt=[ordered]@{schema_version=1;app_id=$AppId;version=$Version;mode='local-evaluation';signer_thumbprint=$CertificateThumbprint.ToUpperInvariant();production_eligible=$false;publication_authorized=$false;files=$records}
$receiptPath=Join-Path $stage 'local-signing-receipt.json'
[IO.File]::WriteAllText($receiptPath,($receipt | ConvertTo-Json -Depth 5),[Text.UTF8Encoding]::new($false))
$null=Assert-Plain $parent $true
if (Test-Path -LiteralPath $out) { throw 'Output appeared during signing; no overwrite' }
[IO.Directory]::Move($stage,$out)
[pscustomobject]@{Scope='LocalEvaluationOnly';AppId=$AppId;Version=$Version;Directory=$out;Receipt=(Join-Path $out 'local-signing-receipt.json');Redistribute=$false}
