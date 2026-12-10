# Local evaluation only: review own root EXEs, sign copies, package exact bytes,
# and create a detached CMS over the generated manifest. No network or trust changes.
[CmdletBinding(SupportsShouldProcess=$true,ConfirmImpact='High')]
param(
    [Parameter(Mandatory=$true)][string]$Profile,
    [Parameter(Mandatory=$true)][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$ProfileSha256,
    [Parameter(Mandatory=$true)][string]$BuildRoot,
    [Parameter(Mandatory=$true)][string]$ReviewedHashes,
    [Parameter(Mandatory=$true)][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$ReviewedHashesSha256,
    [Parameter(Mandatory=$true)][ValidatePattern('^[a-fA-F0-9]{40}$')][string]$CertificateThumbprint,
    [Parameter(Mandatory=$true)][string]$OutputDirectory,
    [Parameter(Mandatory=$true)][switch]$OwnReviewedBuild
)
$ErrorActionPreference='Stop'
if ($env:OS -ne 'Windows_NT' -or !$OwnReviewedBuild) { throw 'Reviewed own Windows evaluation build required' }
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
$profilePath=Plain $Profile $false
$planPath=Plain $ReviewedHashes $false
$source=Plain $BuildRoot $true
if ((Hash $profilePath) -ne $ProfileSha256 -or (Hash $planPath) -ne $ReviewedHashesSha256) { throw 'Reviewed metadata hash mismatch' }
foreach ($path in @($profilePath,$planPath)) { if ((Get-Item -LiteralPath $path).Length -gt 65536) { throw 'Metadata too large' } }
$out=[IO.Path]::GetFullPath($ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDirectory))
$null=Plain ([IO.Path]::GetDirectoryName($out)) $true
if ((Test-Path -LiteralPath $out) -or $out.Equals($source,[StringComparison]::OrdinalIgnoreCase) -or $out.StartsWith($source.TrimEnd('\')+'\',[StringComparison]::OrdinalIgnoreCase)) { throw 'New output outside source required' }
$python=(Get-Command python -CommandType Application -ErrorAction Stop).Source
# Validate the exact reviewed inputs with existing strict Python validators.
$check='import sys; sys.path.insert(0,sys.argv[1]); import windows_dist as w, build_windows_package as b; p=w.validate_profile(w.read_json(sys.argv[2])); q=w.read_json(sys.argv[3]); w.need(type(q) is dict and set(q)=={"app_id","version","files"} and q["app_id"]==p["app_id"] and q["version"]==p["version"] and type(q["files"]) is list and 0<len(q["files"])<=100,"Invalid reviewed plan"); w.need(all(type(x) is dict and set(x)=={"name","sha256"} and isinstance(x["name"],str) and "/" not in x["name"] and x["name"].lower().endswith(".exe") for x in q["files"]),"Root EXEs only"); b.validate_inputs(p,sys.argv[4],[x["name"] for x in q["files"]])'
& $python -c $check $PSScriptRoot $profilePath $planPath $source
if ($LASTEXITCODE -ne 0) { throw 'Reviewed payload contract rejected' }
$profileData=Get-Content -LiteralPath $profilePath -Raw -Encoding UTF8 | ConvertFrom-Json
$plan=Get-Content -LiteralPath $planPath -Raw -Encoding UTF8 | ConvertFrom-Json
$cert=Get-Item -LiteralPath "Cert:\CurrentUser\My\$CertificateThumbprint"
if (!$cert.HasPrivateKey -or $cert.Subject -ne $cert.Issuer -or $cert.FriendlyName -notlike 'AF-Windows local: *' -or $cert.NotBefore -gt (Get-Date) -or $cert.NotAfter -le (Get-Date)) { throw 'Select a current local evaluation certificate' }
if ('1.3.6.1.5.5.7.3.3' -notin @($cert.EnhancedKeyUsageList | ForEach-Object { $_.ObjectId })) { throw 'Code signing usage missing' }
if (!$PSCmdlet.ShouldProcess($out,'Sign reviewed own EXE copies and build local evaluation ZIP and detached manifest')) { return }
New-Item -ItemType Directory -Path $out | Out-Null
$localProfile=Join-Path $out 'profile.json'
$localPlan=Join-Path $out 'reviewed.json'
[IO.File]::Copy($profilePath,$localProfile,$false)
[IO.File]::Copy($planPath,$localPlan,$false)
if ((Hash $localProfile) -ne $ProfileSha256 -or (Hash $localPlan) -ne $ReviewedHashesSha256) { throw 'Metadata changed during preparation' }
$signed=Join-Path $out 'signed'
$receipt=& "$PSScriptRoot\Invoke-AFLocalBuildSigning.ps1" -AppId $profileData.app_id -Version $profileData.version -BuildRoot $source -ReviewedHashes $localPlan -CertificateThumbprint $CertificateThumbprint -OutputDirectory $signed -OwnReviewedBuild -Confirm:$false
$detail=Get-Content -LiteralPath $receipt.Receipt -Raw | ConvertFrom-Json
if ($detail.publication_authorized -ne $false -or $detail.production_eligible -ne $false -or $detail.files.Count -ne $plan.files.Count) { throw 'Unexpected local signature receipt' }
$allow=Join-Path $out 'allowlist.json'
$names=@($plan.files | ForEach-Object {$_.name})
[IO.File]::WriteAllText($allow,(ConvertTo-Json -InputObject $names -Compress),[Text.UTF8Encoding]::new($false))
$package=Join-Path $out 'package'
& $python "$PSScriptRoot\build_windows_package.py" $localProfile $signed $allow $package | Out-Host
if ($LASTEXITCODE -ne 0) { throw 'Package build failed' }
$manifest=Join-Path $package 'manifest.json'
$signature=Join-Path $package 'manifest.p7s'
$archive=Join-Path $package ($profileData.app_id+'-update.zip')
# Verify ZIP member hashes against the actual signing receipts before CMS.
$verify='import sys, json, zipfile, hashlib; z=zipfile.ZipFile(sys.argv[1]); r=json.load(open(sys.argv[2],encoding="utf-8")); expected={x["name"]:x["output_sha256"] for x in r["files"]}; assert set(z.namelist())==set(expected); assert all(hashlib.sha256(z.read(n)).hexdigest()==h for n,h in expected.items())'
& $python -c $verify $archive $receipt.Receipt
if ($LASTEXITCODE -ne 0) { throw 'ZIP does not contain exact signed files' }
Add-Type -AssemblyName System.Security
$bytes=[IO.File]::ReadAllBytes($manifest)
if ($bytes.Length -lt 1 -or $bytes.Length -gt 65536) { throw 'Invalid manifest size' }
$cms=[Security.Cryptography.Pkcs.SignedCms]::new([Security.Cryptography.Pkcs.ContentInfo]::new($bytes),$true)
$signer=[Security.Cryptography.Pkcs.CmsSigner]::new($cert)
$signer.IncludeOption=[Security.Cryptography.X509Certificates.X509IncludeOption]::EndCertOnly
$signer.DigestAlgorithm=[Security.Cryptography.Oid]::new('2.16.840.1.101.3.4.2.1')
$cms.ComputeSignature($signer,$true)
$encoded=$cms.Encode()
$test=[Security.Cryptography.Pkcs.SignedCms]::new([Security.Cryptography.Pkcs.ContentInfo]::new($bytes),$true)
$test.Decode($encoded)
$test.CheckSignature($true)
if (!$test.Detached -or $test.SignerInfos.Count -ne 1 -or $test.SignerInfos[0].Certificate.Thumbprint -ne $CertificateThumbprint) { throw 'Detached CMS signer mismatch' }
$stream=[IO.File]::Open($signature,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
try { $stream.Write($encoded,0,$encoded.Length) } finally { $stream.Dispose() }
$sha=[Security.Cryptography.SHA256]::Create()
try { $pin=[BitConverter]::ToString($sha.ComputeHash($cert.RawData)).Replace('-','').ToLowerInvariant(); $mh=[BitConverter]::ToString($sha.ComputeHash($bytes)).Replace('-','').ToLowerInvariant() } finally { $sha.Dispose() }
$m=Get-Content -LiteralPath $manifest -Raw -Encoding UTF8 | ConvertFrom-Json
if ((Hash $manifest) -ne $mh -or (Hash $archive) -ne $m.sha256 -or (Get-Item -LiteralPath $archive).Length -ne $m.size) { throw 'Final package bytes changed' }
foreach ($entry in $detail.files) {
    if ((Hash (Join-Path $signed $entry.name)) -ne $entry.output_sha256 -or (Hash (Join-Path $source $entry.name)) -ne $entry.input_sha256) { throw 'Signed or original bytes changed' }
}
$files=@(foreach ($path in @($manifest,$signature,$archive)) { @{name=[IO.Path]::GetFileName($path);size=(Get-Item -LiteralPath $path).Length;sha256=(Hash $path)} })
$result=[ordered]@{schema_version=1;mode='local-evaluation';app_id=$profileData.app_id;version=$profileData.version;production_eligible=$false;publication_authorized=$false;manifest_signer_sha256=$pin;cryptographic_signature_verified=$true;files=$files}
$final=Join-Path $out 'payload-receipt.json'
[IO.File]::WriteAllText($final,($result|ConvertTo-Json -Depth 5),[Text.UTF8Encoding]::new($false))
Write-Output $final
