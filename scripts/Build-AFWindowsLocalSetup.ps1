# Build locally signed evaluation distribution components from reviewed sources.
# No trusted-root changes, remote signing, uploads, releases, or app installation.
[CmdletBinding(SupportsShouldProcess=$true,ConfirmImpact='High')]
param(
    [Parameter(Mandatory=$true)][string]$Config,
    [Parameter(Mandatory=$true)][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$ConfigSha256,
    [Parameter(Mandatory=$true)][string]$Icon,
    [Parameter(Mandatory=$true)][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$IconSha256,
    [Parameter(Mandatory=$true)][string]$WrapperGuid,
    [Parameter(Mandatory=$true)][ValidatePattern('^[a-fA-F0-9]{40}$')][string]$CertificateThumbprint,
    [Parameter(Mandatory=$true)][string]$OutputDirectory,
    [Parameter(Mandatory=$true)][switch]$OwnReviewedBuild
)
$ErrorActionPreference='Stop'
if ($env:OS -ne 'Windows_NT' -or !$OwnReviewedBuild) { throw 'Reviewed Windows evaluation build required' }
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
$configPath=Plain $Config $false
$iconPath=Plain $Icon $false
if ((Hash $configPath) -ne $ConfigSha256 -or (Hash $iconPath) -ne $IconSha256) { throw 'Reviewed input hash mismatch' }
if ((Get-Item -LiteralPath $configPath).Length -gt 65536 -or (Get-Item -LiteralPath $iconPath).Length -gt 2097152 -or [IO.Path]::GetExtension($iconPath) -ne '.ico') { throw 'Input size or format unsupported' }
$out=[IO.Path]::GetFullPath($ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDirectory))
$null=Plain ([IO.Path]::GetDirectoryName($out)) $true
if (Test-Path -LiteralPath $out) { throw 'Choose a fresh output directory' }
$python=(Get-Command python -CommandType Application -ErrorAction Stop).Source
$csc=Join-Path ([Environment]::SystemDirectory) '..\Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$csc=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$iscc=Join-Path ([Environment]::GetEnvironmentVariable('ProgramFiles(x86)')) 'Inno Setup 6\ISCC.exe'
foreach ($tool in @($python,$csc,$iscc)) { if (!(Test-Path -LiteralPath $tool -PathType Leaf)) { throw 'Reviewed build tooling unavailable' } }
$cert=Get-Item -LiteralPath "Cert:\CurrentUser\My\$CertificateThumbprint"
if (!$cert.HasPrivateKey -or $cert.Subject -ne $cert.Issuer -or $cert.FriendlyName -notlike 'AF-Windows local: *' -or $cert.NotBefore -gt (Get-Date) -or $cert.NotAfter -le (Get-Date)) { throw 'Choose a current local evaluation certificate' }
$sha=[Security.Cryptography.SHA256]::Create()
try { $pin=[BitConverter]::ToString($sha.ComputeHash($cert.RawData)).Replace('-','').ToLowerInvariant() } finally { $sha.Dispose() }
if (!$PSCmdlet.ShouldProcess($out,'Build and sign three reviewed local evaluation components; no publication')) { return }
New-Item -ItemType Directory -Path $out | Out-Null
$localConfig=Join-Path $out 'fixed-policy.json'
$localIcon=Join-Path $out 'app.ico'
[IO.File]::Copy($configPath,$localConfig,$false)
[IO.File]::Copy($iconPath,$localIcon,$false)
if ((Hash $localConfig) -ne $ConfigSha256 -or (Hash $localIcon) -ne $IconSha256) { throw 'Copied input changed' }
$p=Get-Content -LiteralPath $localConfig -Raw -Encoding utf8 | ConvertFrom-Json
$app=$p.profile.app_id
$version=$p.profile.version
function Run-Python([string[]]$arguments) {
    & $python @arguments | Out-Host
    if ($LASTEXITCODE -ne 0) { throw 'Python build step failed' }
}
$entry=Join-Path $out 'entry.py'
Run-Python @((Join-Path $PSScriptRoot 'render_windows_fixed_setup.py'),'--config',$localConfig,'--output',$entry)
# Validate wrapper GUID before signing any generated file.
Run-Python @('-c','import sys; sys.path.insert(0,sys.argv[1]); import render_windows_registration as r, windows_dist as w; r.wrapper_profile(w.read_json(sys.argv[2]),sys.argv[3])',$PSScriptRoot,$localConfig,$WrapperGuid)
$rawController=Join-Path $out 'controller-raw'
$rawWrapper=Join-Path $out 'wrapper-raw'
$rawBootstrap=Join-Path $out 'bootstrap-raw'
New-Item -ItemType Directory -Path $rawWrapper,$rawBootstrap | Out-Null
Run-Python @('-m','PyInstaller','--noconfirm','--clean','--onefile','--windowed','--name','AF-Online','--paths',$PSScriptRoot,'--icon',$localIcon,'--distpath',$rawController,'--workpath',(Join-Path $out 'build'),'--specpath',$out,'--add-data',((Join-Path $PSScriptRoot 'verify_windows_manifest.ps1')+';.'),'--add-data',((Join-Path $PSScriptRoot 'verify_windows_signatures.ps1')+';.'),$entry)
$records=@()
function Sign-Generated([string]$source,[string]$dest,[string]$role) {
    $name=[IO.Path]::GetFileName($source)
    $plan=Join-Path $out ($role+'-review.json')
    $inputHash=Hash $source
    # This automatic review hash is for the freshly built own source in this
    # isolated recipe, explicitly approved at entry, never arbitrary inputs.
    $data=@{app_id=$app;version=$version;files=@(@{name=$name;sha256=$inputHash})}
    [IO.File]::WriteAllText($plan,($data|ConvertTo-Json -Depth 4),[Text.UTF8Encoding]::new($false))
    $receipt=& (Join-Path $PSScriptRoot 'Invoke-AFLocalBuildSigning.ps1') -AppId $app -Version $version -BuildRoot ([IO.Path]::GetDirectoryName($source)) -ReviewedHashes $plan -CertificateThumbprint $CertificateThumbprint -OutputDirectory $dest -OwnReviewedBuild -Confirm:$false
    $signed=Join-Path $dest $name
    $detail=Get-Content -LiteralPath $receipt.Receipt -Raw | ConvertFrom-Json
    if ($detail.production_eligible -ne $false -or $detail.publication_authorized -ne $false -or $detail.files.Count -ne 1 -or (Hash $signed) -ne $detail.files[0].output_sha256) { throw 'Signing receipt mismatch' }
    return [pscustomobject]@{role=$role;name=$name;path=$signed;size=(Get-Item -LiteralPath $signed).Length;sha256=(Hash $signed);input_sha256=$inputHash}
}
$controller=Sign-Generated (Join-Path $rawController 'AF-Online.exe') (Join-Path $out 'controller-signed') 'controller'
$records+=$controller
$iss=Join-Path $out 'registration.iss'
Run-Python @((Join-Path $PSScriptRoot 'render_windows_registration.py'),'--config',$localConfig,'--payload',$controller.path,'--wrapper-guid',$WrapperGuid,'--reviewed-sha256',$controller.sha256,'--output',$iss)
& $iscc "/DPublishDir=$([IO.Path]::GetDirectoryName($controller.path))" "/DOutputDirPath=$rawWrapper" "/DSetupIconPath=$localIcon" $iss | Out-Host
if ($LASTEXITCODE -ne 0) { throw 'Registration package build failed' }
$generated=@(Get-ChildItem -LiteralPath $rawWrapper -Filter '*-Setup.exe' -File)
if ($generated.Count -ne 1) { throw 'Expected exactly one generated registration package' }
$wrapperName="$app-controller-Setup.exe"
$wrapperRaw=Join-Path $rawWrapper $wrapperName
[IO.File]::Move($generated[0].FullName,$wrapperRaw)
$wrapper=Sign-Generated $wrapperRaw (Join-Path $out 'wrapper-signed') 'wrapper'
$records+=$wrapper
$bootstrapConfig=Join-Path $out 'bootstrap-policy.json'
Run-Python @((Join-Path $PSScriptRoot 'derive_windows_bootstrap_policy.py'),'--config',$localConfig,'--wrapper',$wrapper.path,'--signer-sha256',$pin,'--output',$bootstrapConfig)
$source=Join-Path $out 'Setup.cs'
Run-Python @((Join-Path $PSScriptRoot 'render_windows_bootstrap.py'),'--config',$bootstrapConfig,'--output',$source)
$bootstrapName="$app-Setup.exe"
$bootstrapRaw=Join-Path $rawBootstrap $bootstrapName
$gate=Join-Path $PSScriptRoot 'verify_windows_signatures.ps1'
& $csc /nologo /target:winexe /platform:x64 /optimize+ /r:System.dll /r:System.Drawing.dll /r:System.Windows.Forms.dll "/resource:$gate,verify_windows_signatures.ps1" "/win32icon:$localIcon" "/out:$bootstrapRaw" $source | Out-Host
if ($LASTEXITCODE -ne 0) { throw 'Native bootstrap build failed' }
$bootstrap=Sign-Generated $bootstrapRaw (Join-Path $out 'bootstrap-signed') 'bootstrap'
$records+=$bootstrap
foreach ($record in $records) {
    if ((Hash $record.path) -ne $record.sha256 -or (Get-Item -LiteralPath $record.path).Length -ne $record.size) { throw 'Final artifact changed' }
}
$b=Get-Content -LiteralPath $bootstrapConfig -Raw | ConvertFrom-Json
if ($b.sha256 -ne $wrapper.sha256 -or $b.size -ne $wrapper.size -or $b.asset -ne $wrapper.name -or $b.signer_sha256 -ne $pin) { throw 'Bootstrap/wrapper identity mismatch' }
if ((Hash $localConfig) -ne $ConfigSha256 -or (Hash $localIcon) -ne $IconSha256) { throw 'Build input changed' }
$final=[ordered]@{schema_version=1;app_id=$app;version=$version;mode='local-evaluation';production_eligible=$false;publication_authorized=$false;signer_sha256=$pin;config_sha256=$ConfigSha256.ToLowerInvariant();icon_sha256=$IconSha256.ToLowerInvariant();artifacts=$records}
$receiptPath=Join-Path $out 'build-receipt.json'
[IO.File]::WriteAllText($receiptPath,($final|ConvertTo-Json -Depth 6),[Text.UTF8Encoding]::new($false))
Write-Output $receiptPath
