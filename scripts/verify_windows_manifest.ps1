# Production-policy candidate: verify a detached CMS signature over exact manifest
# bytes. The trusted signer SHA256 must come from independently reviewed policy.
# Never create a key, install trust roots, sign, publish, or accept unsigned fallback.
param(
    [Parameter(Mandatory=$true)][string]$Manifest,
    [Parameter(Mandatory=$true)][string]$Signature,
    [Parameter(Mandatory=$true)][ValidatePattern('^[0-9a-fA-F]{64}$')][string]$ExpectedSignerSha256
)
$ErrorActionPreference='Stop'
if ($PSVersionTable.PSEdition -eq 'Desktop') {
    Add-Type -AssemblyName System.Security
} else {
    Add-Type -AssemblyName System.Security.Cryptography.Pkcs
}
function Get-Sha256Hex([byte[]]$Bytes) {
    $sha=[Security.Cryptography.SHA256]::Create()
    try { return [BitConverter]::ToString($sha.ComputeHash($Bytes)).Replace('-','').ToLowerInvariant() }
    finally { $sha.Dispose() }
}
function Read-BoundedFile([string]$Path,[int]$Limit) {
    $item=Get-Item -LiteralPath $Path -Force
    if ($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $item.Length -lt 1 -or $item.Length -gt $Limit) { throw 'Invalid signature/manifest input' }
    $bytes=[IO.File]::ReadAllBytes($item.FullName)
    if ($bytes.Length -lt 1 -or $bytes.Length -gt $Limit) { throw 'Invalid signature/manifest size' }
    return ,$bytes
}
$manifestBytes=Read-BoundedFile $Manifest 65536
$sigBytes=Read-BoundedFile $Signature 262144
$content=[Security.Cryptography.Pkcs.ContentInfo]::new([byte[]]$manifestBytes)
$cms=[Security.Cryptography.Pkcs.SignedCms]::new($content,$true)
$cms.Decode([byte[]]$sigBytes)
if (!$cms.Detached -or $cms.SignerInfos.Count -ne 1) { throw 'Exactly one detached manifest signer required' }
$cert=$cms.SignerInfos[0].Certificate
if (!$cert) { throw 'Missing manifest signing certificate' }
$actual=Get-Sha256Hex $cert.RawData
if ($actual -ne $ExpectedSignerSha256) { throw 'Unexpected manifest signing certificate' }
# Cryptographic validation first; pin is NOT a substitute for chain trust.
try { $cms.CheckSignature($true) } catch { throw 'Manifest cryptographic signature verification failed' }
$eku=@($cert.Extensions | Where-Object {$_.Oid.Value -eq '2.5.29.37'})
if ($eku.Count -ne 1 -or !($eku[0].EnhancedKeyUsages | Where-Object {$_.Value -eq '1.3.6.1.5.5.7.3.3'})) { throw 'Explicit code signing EKU required' }
$chain=[Security.Cryptography.X509Certificates.X509Chain]::new()
try {
    $chain.ChainPolicy.RevocationMode=[Security.Cryptography.X509Certificates.X509RevocationMode]::Online
    $chain.ChainPolicy.RevocationFlag=[Security.Cryptography.X509Certificates.X509RevocationFlag]::ExcludeRoot
    $chain.ChainPolicy.VerificationFlags=[Security.Cryptography.X509Certificates.X509VerificationFlags]::NoFlag
    $chain.ChainPolicy.UrlRetrievalTimeout=[TimeSpan]::FromSeconds(15)
    [void]$chain.ChainPolicy.ApplicationPolicy.Add([Security.Cryptography.Oid]::new('1.3.6.1.5.5.7.3.3'))
    $chain.ChainPolicy.ExtraStore.AddRange($cms.Certificates)
    if (!$chain.Build($cert)) { throw 'Manifest signer chain is not trusted or could not be validated' }
    $cms.CheckSignature($false)
} finally { $chain.Dispose() }
# No timestamp/expiry extension: certificate must be valid now. Independent
# trusted policy and actual positive provider verification remain release gates.
Get-Sha256Hex $manifestBytes
