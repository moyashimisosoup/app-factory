# Read-only Authenticode gate. Does not sign, enroll, trust new roots, or publish.
# Expected certificate SHA256 MUST come from an independently reviewed policy,
# not from the candidate binary or its adjacent manifest.
param(
    [Parameter(Mandatory=$true)][string]$Root,
    [Parameter(Mandatory=$true)][string]$Allowlist,
    [Parameter(Mandatory=$true)][ValidatePattern('^[0-9a-fA-F]{64}$')][string]$ExpectedSignerSha256
)
$ErrorActionPreference='Stop'
$resolved=(Resolve-Path -LiteralPath $Root).ProviderPath
$rootItem=Get-Item -LiteralPath $resolved -Force
if (!$rootItem.PSIsContainer -or ($rootItem.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Unsafe signing root' }
$entries=Get-Content -LiteralPath $Allowlist -Raw | ConvertFrom-Json -NoEnumerate
if ($entries -isnot [array] -or $entries.Count -lt 1 -or $entries.Count -gt 10000) { throw 'Invalid signing allowlist' }
$seen=[Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
foreach ($relative in $entries) {
    if ($relative -isnot [string] -or $relative -notmatch '^[A-Za-z0-9][A-Za-z0-9 ._()/\-]{0,239}\.(exe|dll|msi)$') { throw 'Unsafe signing path' }
    $parts=$relative.Split('/')
    $path=$resolved
    foreach ($part in $parts) {
        if ($part -in @('.','..','') -or $part.EndsWith('.') -or $part.EndsWith(' ')) { throw 'Unsafe path component' }
        $path=Join-Path $path $part
        $item=Get-Item -LiteralPath $path -Force
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Link or reparse point' }
    }
    if (!$seen.Add($relative) -or $item.PSIsContainer) { throw 'Duplicate or invalid signing target' }
    $sig=Get-AuthenticodeSignature -LiteralPath $path
    if ($sig.Status -ne 'Valid' -or !$sig.SignerCertificate -or !$sig.TimeStamperCertificate) { throw 'Missing valid timestamped Authenticode signature' }
    $sha=[Security.Cryptography.SHA256]::Create()
    try { $fingerprint=[Convert]::ToHexString($sha.ComputeHash($sig.SignerCertificate.RawData)) }
    finally { $sha.Dispose() }
    if ($fingerprint -ne $ExpectedSignerSha256) { throw 'Unexpected signing certificate' }
}
Write-Host "Authenticode policy: all $($entries.Count) explicitly listed files passed Windows trust status, certificate pin and timestamp presence"
