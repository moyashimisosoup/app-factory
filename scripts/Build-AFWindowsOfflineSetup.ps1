# Own-use offline evaluation Setup. No network, trust enrollment, purchase or publication.
[CmdletBinding(SupportsShouldProcess=$true,ConfirmImpact='High')]
param(
 [Parameter(Mandatory=$true)][string]$Profile,
 [Parameter(Mandatory=$true)][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$ProfileSha256,
 [Parameter(Mandatory=$true)][string]$BuildRoot,
 [Parameter(Mandatory=$true)][string]$ReviewedHashes,
 [Parameter(Mandatory=$true)][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$ReviewedHashesSha256,
 [Parameter(Mandatory=$true)][string]$Icon,
 [Parameter(Mandatory=$true)][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$IconSha256,
 [Parameter(Mandatory=$true)][string]$DependencyNotice,
 [Parameter(Mandatory=$true)][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$DependencyNoticeSha256,
 [Parameter(Mandatory=$true)][ValidatePattern('^[a-fA-F0-9]{40}$')][string]$CertificateThumbprint,
 [Parameter(Mandatory=$true)][string]$OutputDirectory,
 [Parameter(Mandatory=$true)][switch]$OwnReviewedBuild,
 [Parameter(Mandatory=$true)][switch]$ToolRightsReviewed,
 [switch]$IncludeMaintenanceSetup
)
$ErrorActionPreference='Stop'
if ($env:OS -ne 'Windows_NT' -or !$OwnReviewedBuild -or !$ToolRightsReviewed) { throw 'Reviewed own build and tool rights required' }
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
function Hash([string]$path) { (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() }
function Json([string]$path,$value) { [IO.File]::WriteAllText($path,($value|ConvertTo-Json -Depth 8),[Text.UTF8Encoding]::new($false)) }
$p=Plain $Profile $false
$q=Plain $ReviewedHashes $false
$i=Plain $Icon $false
$n=Plain $DependencyNotice $false
$source=Plain $BuildRoot $true
$inputs=@(@{path=$p;sha=$ProfileSha256;max=65536},@{path=$q;sha=$ReviewedHashesSha256;max=65536},@{path=$i;sha=$IconSha256;max=2097152},@{path=$n;sha=$DependencyNoticeSha256;max=1048576})
foreach($entry in $inputs) {
    $len=(Get-Item -LiteralPath $entry.path).Length
    if ($len -lt 1 -or $len -gt $entry.max -or (Hash $entry.path) -ne $entry.sha) { throw 'Reviewed input mismatch' }
}
if ([IO.Path]::GetExtension($i) -ne '.ico') { throw 'Reviewed ICO required' }
$out=[IO.Path]::GetFullPath($ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDirectory))
$null=Plain ([IO.Path]::GetDirectoryName($out)) $true
if ((Test-Path -LiteralPath $out) -or $out.Equals($source,[StringComparison]::OrdinalIgnoreCase) -or $out.StartsWith($source.TrimEnd('\')+'\',[StringComparison]::OrdinalIgnoreCase)) { throw 'Fresh output outside source required' }
$python=(Get-Command python -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
& $python "$PSScriptRoot\windows_local_payload_checks.py" review $p $q $source | Out-Host
if ($LASTEXITCODE -ne 0) { throw 'Payload preflight rejected' }
$profileData=Get-Content -LiteralPath $p -Raw -Encoding UTF8 | ConvertFrom-Json
if ($profileData.update_adapter -ne 'offline-fixture' -or $profileData.rollback_policy -ne 'compatible') { throw 'New compatible offline evaluation profile required' }
$cert=Get-Item -LiteralPath "Cert:\CurrentUser\My\$CertificateThumbprint"
if (!$cert.HasPrivateKey -or $cert.Subject -ne $cert.Issuer -or $cert.FriendlyName -notlike 'AF-Windows local: *' -or $cert.NotBefore -gt (Get-Date) -or $cert.NotAfter -le (Get-Date)) { throw 'Current local evaluation certificate required' }
if ('1.3.6.1.5.5.7.3.3' -notin @($cert.EnhancedKeyUsageList|ForEach-Object {$_.ObjectId})) { throw 'Code signing usage missing' }
$csc=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$iscc=Join-Path ([Environment]::GetEnvironmentVariable('ProgramFiles(x86)')) 'Inno Setup 6\ISCC.exe'
foreach($tool in @($csc,$iscc)) { $null=Plain $tool $false }
$pyversion=& $python -m PyInstaller --version
if ($LASTEXITCODE -ne 0 -or ($pyversion -join '').Trim() -ne '6.22.3') { throw 'Preinstalled reviewed PyInstaller 6.22.3 required' }
if (!$PSCmdlet.ShouldProcess($out,'Build own-use offline signed evaluation Setup; no publication')) { return }
New-Item -ItemType Directory -Path $out | Out-Null
$localProfile=Join-Path $out 'app-dist.json'
$localPlan=Join-Path $out 'reviewed.json'
$localIcon=Join-Path $out 'app.ico'
$localNotice=Join-Path $out 'dependency-notice.txt'
$destinations=@($localProfile,$localPlan,$localIcon,$localNotice)
for($j=0;$j -lt $inputs.Count;$j++){
    [IO.File]::Copy($inputs[$j].path,$destinations[$j],$false)
    if ((Hash $destinations[$j]) -ne $inputs[$j].sha) { throw 'Copied input changed' }
}
$payloadOut=Join-Path $out 'app-payload'
$pr=& "$PSScriptRoot\Build-AFWindowsLocalPayload.ps1" -Profile $localProfile -ProfileSha256 $ProfileSha256 -BuildRoot $source -ReviewedHashes $localPlan -ReviewedHashesSha256 $ReviewedHashesSha256 -CertificateThumbprint $CertificateThumbprint -OutputDirectory $payloadOut -OwnReviewedBuild -Confirm:$false
$receipt=Get-Content -LiteralPath $pr -Raw | ConvertFrom-Json
if ($receipt.production_eligible -ne $false -or $receipt.publication_authorized -ne $false -or !$receipt.cryptographic_signature_verified -or $receipt.app_id -ne $profileData.app_id -or $receipt.version -ne $profileData.version) { throw 'Payload receipt mismatch' }
$app=$profileData.app_id
$version=$profileData.version
$raw=Join-Path $out 'runtime-raw'
New-Item -ItemType Directory -Path $raw | Out-Null
$cs=Join-Path $out 'Launcher.cs'
& $python "$PSScriptRoot\render_windows_launcher.py" $localProfile $cs
if ($LASTEXITCODE -ne 0) { throw 'Launcher render failed' }
& $csc /nologo /target:exe /platform:x64 "/win32icon:$localIcon" "/out:$raw\AFLauncher.exe" $cs | Out-Host
if ($LASTEXITCODE -ne 0) { throw 'Launcher compile failed' }
& $python -m PyInstaller --noconfirm --clean --onefile --console --name af-update-worker --distpath $raw --workpath (Join-Path $out 'build') --specpath $out "$PSScriptRoot\windows_update_worker.py" | Out-Host
if ($LASTEXITCODE -ne 0) { throw 'Worker build failed' }
$runtimePlan=Join-Path $out 'runtime-reviewed.json'
$runtimeNames=@('AFLauncher.exe','af-update-worker.exe')
Json $runtimePlan @{app_id=$app;version=$version;files=@(foreach($name in $runtimeNames){@{name=$name;sha256=(Hash (Join-Path $raw $name))}})}
$signed=Join-Path $out 'runtime-signed'
$rr=& "$PSScriptRoot\Invoke-AFLocalBuildSigning.ps1" -AppId $app -Version $version -BuildRoot $raw -ReviewedHashes $runtimePlan -CertificateThumbprint $CertificateThumbprint -OutputDirectory $signed -OwnReviewedBuild -Confirm:$false
$rd=Get-Content -LiteralPath $rr.Receipt -Raw | ConvertFrom-Json
if ($rd.files.Count -ne 2 -or $rd.production_eligible -ne $false -or $rd.publication_authorized -ne $false) { throw 'Runtime receipt mismatch' }
$bundle=Join-Path $out 'installer-payload'
$initial=Join-Path $bundle 'initial'
New-Item -ItemType Directory -Path $initial -Force | Out-Null
foreach($name in $runtimeNames){
    $file=Join-Path $signed $name
    $entry=$rd.files|Where-Object {$_.name -ceq $name}
    if ((Hash $file) -ne $entry.output_sha256) { throw 'Signed runtime changed' }
    [IO.File]::Copy($file,(Join-Path $bundle $name),$false)
}
[IO.File]::Copy($localProfile,(Join-Path $bundle 'app-dist.json'),$false)
[IO.File]::Copy($localNotice,(Join-Path $bundle 'dependency-notice.txt'),$false)
$mit=Plain (Join-Path $PSScriptRoot '..\LICENSES\AF-WINDOWS-MIT.txt') $false
[IO.File]::Copy($mit,(Join-Path $bundle 'AF-WINDOWS-MIT.txt'),$false)
$names=@($runtimeNames)+@('app-dist.json','dependency-notice.txt','AF-WINDOWS-MIT.txt')
if ($IncludeMaintenanceSetup) {
    $ident=@{}
    foreach($key in @('app_id','installer_guid','exe','architecture','channel','data_schema','rollback_policy','signing_policy')) {
        $ident[$key]=$profileData.$key
    }
    $fixedHashes=@{}
    foreach($name in $names) { $fixedHashes[$name]=Hash (Join-Path $bundle $name) }
    Json (Join-Path $bundle 'af-runtime-receipt.json') @{schema_version=1;identity=$ident;version=$version;files=$fixedHashes}
    $names+='af-runtime-receipt.json'
}
foreach($name in @('manifest.json','manifest.p7s',"$app-update.zip")){
    $src=Join-Path $payloadOut ('package\'+$name)
    $entry=$receipt.files|Where-Object {$_.name -ceq $name}
    if ((Hash $src) -ne $entry.sha256 -or (Get-Item -LiteralPath $src).Length -ne $entry.size) { throw 'Initial payload changed' }
    [IO.File]::Copy($src,(Join-Path $initial $name),$false)
    $names+=('initial/'+$name)
}
$digest=($receipt.files|Where-Object {$_.name -ceq 'manifest.json'}).sha256
$setupProfile=Join-Path $out 'installer-profile.json'
$sp=Get-Content -LiteralPath $localProfile -Raw | ConvertFrom-Json
$sp.exe='AFLauncher.exe'
Json $setupProfile $sp
$allow=Join-Path $out 'installer-allowlist.json'
Json $allow $names
$iss=Join-Path $out 'setup.iss'
& $python "$PSScriptRoot\render_windows_installer.py" $setupProfile $iss --build-root $bundle --allowlist $allow --bootstrap-sha256 $digest
if ($LASTEXITCODE -ne 0) { throw 'Installer render failed' }
$before=@(foreach($name in $names){@{name=$name;sha256=(Hash (Join-Path $bundle $name))}})
$rawSetup=Join-Path $out 'setup-raw'
$finalSetup=Join-Path $out 'setup-signed'
New-Item -ItemType Directory -Path $rawSetup,$finalSetup | Out-Null
& $iscc "/DPublishDir=$bundle" "/DOutputDirPath=$rawSetup" "/DSetupIconPath=$localIcon" $iss | Out-Host
if ($LASTEXITCODE -ne 0) { throw 'Setup compile failed' }
if ($IncludeMaintenanceSetup) {
    $maintenanceIss=Join-Path $out 'maintenance.iss'
    & $python "$PSScriptRoot\render_windows_maintenance_setup.py" $setupProfile $maintenanceIss --build-root $bundle --allowlist $allow --bootstrap-sha256 $digest
    if ($LASTEXITCODE -ne 0) { throw 'Maintenance render failed' }
    & $iscc "/DPublishDir=$bundle" "/DOutputDirPath=$rawSetup" "/DSetupIconPath=$localIcon" $maintenanceIss | Out-Host
    if ($LASTEXITCODE -ne 0) { throw 'Maintenance compile failed' }
}
foreach($entry in $before){ if ((Hash (Join-Path $bundle $entry.name)) -ne $entry.sha256) { throw 'Bundled bytes changed' } }
$setupName="$app-Setup.exe"
$rawExe=Join-Path $rawSetup $setupName
$finalExe=Join-Path $finalSetup $setupName
$signedResult=& "$PSScriptRoot\Sign-AFLocalExecutableCopy.ps1" -InputFile $rawExe -ExpectedSha256 (Hash $rawExe) -CertificateThumbprint $CertificateThumbprint -OutputFile $finalExe -OwnReviewedArtifact -Confirm:$false
if ($signedResult.Redistribute -or $signedResult.Scope -ne 'LocalEvaluationOnly' -or $signedResult.SignerThumbprint -ne $CertificateThumbprint -or (Hash $finalExe) -ne $signedResult.OutputSha256) { throw 'Final Setup signing mismatch' }
foreach($j in 0..3){if ((Hash $destinations[$j]) -ne $inputs[$j].sha -or (Hash $inputs[$j].path) -ne $inputs[$j].sha) {throw 'Reviewed inputs changed'}}
$record=[ordered]@{schema_version=1;app_id=$app;version=$version;mode='local-offline-evaluation';production_eligible=$false;publication_authorized=$false;setup=@{name=$setupName;path=$finalExe;size=(Get-Item -LiteralPath $finalExe).Length;sha256=(Hash $finalExe)};manifest_sha256=$digest;signer_thumbprint=$CertificateThumbprint;bundled_files=$before;dependency_notice_sha256=$DependencyNoticeSha256.ToLowerInvariant()}
if ($IncludeMaintenanceSetup) {
    $maintenanceName="$app-Maintenance.exe"
    $rawMaintenance=Join-Path $rawSetup $maintenanceName
    $finalMaintenance=Join-Path $finalSetup $maintenanceName
    $mr=& "$PSScriptRoot\Sign-AFLocalExecutableCopy.ps1" -InputFile $rawMaintenance -ExpectedSha256 (Hash $rawMaintenance) -CertificateThumbprint $CertificateThumbprint -OutputFile $finalMaintenance -OwnReviewedArtifact -Confirm:$false
    if ($mr.Redistribute -or $mr.Scope -ne 'LocalEvaluationOnly' -or $mr.SignerThumbprint -ne $CertificateThumbprint -or (Hash $finalMaintenance) -ne $mr.OutputSha256) { throw 'Maintenance signing mismatch' }
    $record['maintenance_setup']=@{name=$maintenanceName;path=$finalMaintenance;size=(Get-Item -LiteralPath $finalMaintenance).Length;sha256=(Hash $finalMaintenance)}
    $record['install_setup']=$record['setup']
    $entryIss=Join-Path $out 'unified.iss'
    & $python "$PSScriptRoot\render_windows_unified_setup.py" $localProfile $entryIss --child-root $finalSetup --install-sha256 $record.install_setup.sha256 --maintenance-sha256 $record.maintenance_setup.sha256
    if ($LASTEXITCODE -ne 0) { throw 'Unified Setup render failed' }
    $entryRaw=Join-Path $out 'unified-raw'
    $entrySigned=Join-Path $out 'unified-signed'
    New-Item -ItemType Directory -Path $entryRaw,$entrySigned | Out-Null
    & $iscc "/DChildDir=$finalSetup" "/DOutputDirPath=$entryRaw" "/DSetupIconPath=$localIcon" $entryIss | Out-Host
    if ($LASTEXITCODE -ne 0) { throw 'Unified Setup compile failed' }
    if ((Hash $finalExe) -ne $record.install_setup.sha256 -or (Hash $finalMaintenance) -ne $record.maintenance_setup.sha256) { throw 'Embedded children changed' }
    $entryExe=Join-Path $entryRaw $setupName
    $entryFinal=Join-Path $entrySigned $setupName
    $ur=& "$PSScriptRoot\Sign-AFLocalExecutableCopy.ps1" -InputFile $entryExe -ExpectedSha256 (Hash $entryExe) -CertificateThumbprint $CertificateThumbprint -OutputFile $entryFinal -OwnReviewedArtifact -Confirm:$false
    if ($ur.Redistribute -or $ur.Scope -ne 'LocalEvaluationOnly' -or $ur.SignerThumbprint -ne $CertificateThumbprint -or (Hash $entryFinal) -ne $ur.OutputSha256) { throw 'Unified Setup signing mismatch' }
    $record['setup']=@{name=$setupName;path=$entryFinal;size=(Get-Item -LiteralPath $entryFinal).Length;sha256=(Hash $entryFinal)}
    $record['entry_mode']='unified-offline'
}
$recordPath=Join-Path $out 'offline-setup-receipt.json'
Json $recordPath $record
Write-Output $recordPath
