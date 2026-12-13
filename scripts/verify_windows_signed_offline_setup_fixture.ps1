# Hosted synthetic own-use offline Setup acceptance; never distribute its outputs.
$ErrorActionPreference='Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') { throw 'Hosted fixture required' }
$root=Join-Path $env:RUNNER_TEMP 'af-signed-offline-setup'
$png=Join-Path $root 'png'
New-Item -ItemType Directory -Path $png -Force | Out-Null
$ico=Join-Path $root 'sample.ico'
python scripts/create_signed_setup_icon_fixture.py $png $ico (Join-Path $root 'unused.json')
if ($LASTEXITCODE -ne 0) { throw 'Icon fixture failed' }
$notice=Join-Path $root 'notice.txt'
[IO.File]::WriteAllText($notice,'Synthetic CI only; no redistributed dependency notice is claimed.')
$cert=& "$PSScriptRoot\New-AFLocalSigningCertificate.ps1" -Label 'AF offline Setup fixture' -Years 1 -Confirm:$false
$p=Get-Content -LiteralPath 'templates/windows-distribution/app-dist.example.json' -Raw -Encoding UTF8 | ConvertFrom-Json
$p.app_id='af-signed-offline-setup-fixture'
$p.installer_guid='91482519-d119-44b6-8cd5-9f28c5c326a3'
$p.display_name='AF Signed Offline Fixture'
$csc=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
function Hash([string]$path){(Get-FileHash -LiteralPath $path).Hash.ToLowerInvariant()}
function Build([string]$ver){
    $p.version=$ver
    $dir=Join-Path $root $ver
    $raw=Join-Path $dir 'raw'
    New-Item -ItemType Directory -Path $raw -Force | Out-Null
    $profile=Join-Path $dir 'profile.json'
    [IO.File]::WriteAllText($profile,($p|ConvertTo-Json -Depth 8),[Text.UTF8Encoding]::new($false))
    $cs=Join-Path $dir 'Sample.cs'
    [IO.File]::WriteAllText($cs,('public class Sample {{ public static int Main(string[] args) {{ if(args.Length==1 && args[0]=="--af-update-smoke") System.Console.WriteLine("AF-WINDOWS-SMOKE-OK"); else System.Console.WriteLine("{0}"); return 0; }} }}' -f $ver))
    $exe=Join-Path $raw $p.exe
    & $csc /nologo /target:exe "/win32icon:$ico" "/out:$exe" $cs | Out-Host
    if ($LASTEXITCODE -ne 0) { throw 'Sample compile failed' }
    $plan=Join-Path $dir 'reviewed.json'
    [IO.File]::WriteAllText($plan,(@{app_id=$p.app_id;version=$ver;files=@(@{name=$p.exe;sha256=(Hash $exe)})}|ConvertTo-Json -Depth 4),[Text.UTF8Encoding]::new($false))
    return @{Profile=$profile;ProfileSha256=(Hash $profile);BuildRoot=$raw;ReviewedHashes=$plan;ReviewedHashesSha256=(Hash $plan);CertificateThumbprint=$cert.Thumbprint;OwnReviewedBuild=$true}
}
$a=Build '0.1.0'
$out=Join-Path $root 'setup'
$argsSetup=@{Icon=$ico;IconSha256=(Hash $ico);DependencyNotice=$notice;DependencyNoticeSha256=(Hash $notice);ToolRightsReviewed=$true;IncludeMaintenanceSetup=$true;OutputDirectory=$out}
& "$PSScriptRoot\Build-AFWindowsOfflineSetup.ps1" @a @argsSetup -WhatIf
if (Test-Path -LiteralPath $out) { throw 'WhatIf wrote output' }
$record=& "$PSScriptRoot\Build-AFWindowsOfflineSetup.ps1" @a @argsSetup -Confirm:$false
$r=Get-Content -LiteralPath $record -Raw | ConvertFrom-Json
if ($r.production_eligible -ne $false -or $r.publication_authorized -ne $false -or (Hash $r.setup.path) -ne $r.setup.sha256 -or (Get-AuthenticodeSignature -LiteralPath $r.setup.path).SignerCertificate.Thumbprint -ne $cert.Thumbprint) { throw 'Setup receipt mismatch' }
$install=Join-Path $env:LOCALAPPDATA ('Programs\'+$p.app_id)
$appHome=Join-Path $env:LOCALAPPDATA $p.app_id
$managed=Join-Path $appHome 'managed'
$key='HKCU:\Software\AppFactoryApps\'+$p.app_id
$arp='HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{'+$p.installer_guid+'}_is1'
$desktop=Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) ($p.app_id+'.lnk')
$menu=Join-Path ([Environment]::GetFolderPath('Programs')) ($p.app_id+'\'+$p.app_id+'.lnk')
foreach($path in @($install,$appHome,$key,$arp,$desktop,$menu)){ if(Test-Path -LiteralPath $path){throw 'Fixture collision'} }
New-Item -ItemType Directory -Path (Join-Path $appHome 'data') -Force | Out-Null
$canary=Join-Path $appHome 'data\keep.txt'
[IO.File]::WriteAllText($canary,'fictional data')
$keep=Hash $canary
function Run-Setup($rec=$r,[string]$mode='install',[bool]$expectSuccess=$true) {
    if ($rec.entry_mode -ne 'unified-offline' -or (Hash $rec.setup.path) -ne $rec.setup.sha256 -or (Get-AuthenticodeSignature -LiteralPath $rec.setup.path).SignerCertificate.Thumbprint -ne $cert.Thumbprint) { throw 'Unified Setup receipt mismatch' }
    $arguments=@('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/LANG=japanese','/TASKS=desktopicon')
    if ($mode) { $arguments+=('/AFOPERATION='+$mode) }
    # The entry must be self-contained; run a copy without adjacent children.
    $isolated=Join-Path $root 'isolated-entry'
    New-Item -ItemType Directory -Path $isolated -Force | Out-Null
    $exe=Join-Path $isolated 'Only-Setup.exe'
    [IO.File]::Copy($rec.setup.path,$exe,$true)
    $proc=Start-Process -FilePath $exe -ArgumentList $arguments -PassThru
    if (!$proc.WaitForExit(180000)) {$proc.Kill();throw 'Unified Setup timed out'}
    if (($proc.ExitCode -eq 0) -ne $expectSuccess) { throw "Unexpected unified Setup exit: $($proc.ExitCode) for $mode" }
}
function Run-Maintenance($rec,[string]$mode,[bool]$expectSuccess=$true) {
    if (!$rec.maintenance_setup -or (Hash $rec.maintenance_setup.path) -ne $rec.maintenance_setup.sha256 -or (Get-AuthenticodeSignature -LiteralPath $rec.maintenance_setup.path).SignerCertificate.Thumbprint -ne $cert.Thumbprint) { throw 'Maintenance receipt mismatch' }
    $arguments=@('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/LANG=japanese')
    if ($mode) { $arguments+=('/AFMAINTENANCE='+$mode) }
    $proc=Start-Process -FilePath $rec.maintenance_setup.path -ArgumentList $arguments -PassThru
    if (!$proc.WaitForExit(120000)) {$proc.Kill();throw 'Maintenance timed out'}
    if (($proc.ExitCode -eq 0) -ne $expectSuccess) { throw "Unexpected maintenance exit: $($proc.ExitCode) for $mode" }
}
function Launch([string]$ver){
    $res=& (Join-Path $install 'AFLauncher.exe')
    if ($LASTEXITCODE -ne 0 -or ($res -join '').Trim() -ne $ver){throw "Launch failed: $ver"}
    $file=Join-Path $managed ('versions\'+$ver+'\'+$p.exe)
    $expected=if($ver -eq '0.1.0'){Join-Path $out ('app-payload\signed\'+$p.exe)}elseif($ver -eq '0.2.0'){Join-Path $root ('B-setup\app-payload\signed\'+$p.exe)}else{Join-Path $root ('C-setup\app-payload\signed\'+$p.exe)}
    if ((Hash $file) -ne (Hash $expected) -or (Get-AuthenticodeSignature -LiteralPath $file).SignerCertificate.Thumbprint -ne $cert.Thumbprint -or (Hash $canary) -ne $keep){throw 'Signed app or data mismatch'}
}
Run-Maintenance $r 'repair' $false
Run-Setup $r '' $false
Run-Setup $r 'repair' $false
Run-Setup
Launch '0.1.0'
foreach($path in @($desktop,$menu,$key,$arp,(Join-Path $install 'AF-WINDOWS-MIT.txt'),(Join-Path $install 'dependency-notice.txt'))){if(!(Test-Path -LiteralPath $path)){throw 'Registration or notice missing'}}
foreach($file in @('AFLauncher.exe','af-update-worker.exe')){
    $entry=$r.bundled_files|Where-Object {$_.name -ceq $file}
    if((Hash (Join-Path $install $file)) -ne $entry.sha256 -or (Get-AuthenticodeSignature -LiteralPath (Join-Path $install $file)).SignerCertificate.Thumbprint -ne $cert.Thumbprint){throw 'Installed runtime signer or byte mismatch'}
}
$worker=Join-Path $install 'af-update-worker.exe'
$active=Join-Path $managed ('versions\0.1.0\'+$p.exe)
$state=Join-Path $managed 'active-state.json'
$stateA=Hash $state
[IO.File]::WriteAllText($active,'damaged app')
[IO.File]::WriteAllText($worker,'damaged worker')
$damagedWorker=Hash $worker
$damagedApp=Hash $active
Run-Setup $r '' $false
if ((Hash $active) -ne $damagedApp -or (Hash $state) -ne $stateA) { throw 'Unselected maintenance wrote changes' }
Run-Setup $r 'repair'
if ((Hash $active) -ne (Hash (Join-Path $out ('app-payload\signed\'+$p.exe))) -or (Hash $state) -ne $stateA -or (Hash $worker) -eq $damagedWorker) { throw 'Independent repair mismatch' }
Launch '0.1.0'
$activeReceipt=Join-Path $managed 'versions\0.1.0\receipt.json'
$activeReceiptHash=Hash $activeReceipt
[IO.File]::WriteAllText($activeReceipt,'corrupt payload receipt')
Run-Setup $r 'repair' $false
Run-Setup $r 'restore-receipt'
if ((Hash $activeReceipt) -ne $activeReceiptHash -or (Hash $state) -ne $stateA) { throw 'Corrupt payload receipt recovery mismatch' }
Remove-Item -LiteralPath $activeReceipt
Run-Setup $r 'restore-receipt'
if ((Hash $activeReceipt) -ne $activeReceiptHash -or (Hash $state) -ne $stateA) { throw 'Missing payload receipt recovery mismatch' }
Launch '0.1.0'
[IO.File]::WriteAllText((Join-Path $install 'AFLauncher.exe'),'damaged launcher')
Run-Setup $r 'repair'
Launch '0.1.0'
Remove-Item -LiteralPath $menu,$desktop
Run-Setup $r 'reinstall'
Launch '0.1.0'
if (!(Test-Path -LiteralPath $menu) -or !(Test-Path -LiteralPath $desktop)) { throw 'Reinstall did not restore shortcuts' }
$b=Build '0.2.0'
$bo=Join-Path $root 'B-setup'
$argsB=$argsSetup.Clone()
$argsB.OutputDirectory=$bo
$bRecord=& "$PSScriptRoot\Build-AFWindowsOfflineSetup.ps1" @b @argsB -Confirm:$false
$bReceipt=Get-Content -LiteralPath $bRecord -Raw | ConvertFrom-Json
[IO.File]::WriteAllText($worker,'damaged worker again')
$damagedWorker=Hash $worker
Run-Setup $bReceipt 'update'
$stateB=Hash $state
if ((Hash $worker) -eq $damagedWorker -or (Hash $canary) -ne $keep) { throw 'Independent update failed to restore runtime or preserve data' }
Launch '0.2.0'
Run-Setup $r 'repair' $false
Run-Setup $bReceipt 'update'
if ((Hash $state) -ne $stateB) { throw 'Rejected maintenance changed state' }
Run-Setup $bReceipt 'recover'
Run-Setup $bReceipt 'rollback'
Launch '0.1.0'
$stateAfterRollback=Hash $state
[IO.File]::WriteAllText($state,'corrupt pointer')
Run-Setup $bReceipt 'restore-state'
if ((Hash $state) -ne $stateAfterRollback) { throw 'State mirror did not restore exact rollback state' }
Launch '0.1.0'
Remove-Item -LiteralPath $state
Run-Setup $bReceipt 'restore-state'
if ((Hash $state) -ne $stateAfterRollback) { throw 'Missing pointer recovery mismatch' }
Launch '0.1.0'
$c=Build '0.3.0'
$co=Join-Path $root 'C-setup'
$argsC=$argsSetup.Clone()
$argsC.OutputDirectory=$co
$cRecord=& "$PSScriptRoot\Build-AFWindowsOfflineSetup.ps1" @c @argsC -Confirm:$false
$cReceipt=Get-Content -LiteralPath $cRecord -Raw | ConvertFrom-Json
[IO.File]::WriteAllText($active,'damaged old payload')
[IO.File]::WriteAllText($worker,'damaged worker before C')
Run-Setup $cReceipt 'update'
Launch '0.3.0'
$sc=Get-Content -LiteralPath $state -Raw | ConvertFrom-Json
if ($sc.previous -ne '0.2.0' -or $sc.high_water -ne '0.3.0' -or [IO.File]::ReadAllText($active) -ne 'damaged old payload') { throw 'Damaged upgrade did not preserve healthy fallback and old files' }
Run-Setup $cReceipt 'rollback'
Launch '0.2.0'
$ownedUninstall=Get-ItemProperty -LiteralPath $key
$unins=Get-Item -LiteralPath $ownedUninstall.AFUninstallPath
$log=[IO.Path]::ChangeExtension($unins.FullName,'.dat')
$logOriginal=Hash $log
$uninsOriginal=Hash $unins.FullName
Run-Setup $cReceipt 'backup-uninstaller'
$extra=Join-Path $install 'unrelated.txt'
[IO.File]::WriteAllText($extra,'unrelated canary')
[IO.File]::WriteAllText($log,'damaged uninstall log')
Remove-Item -LiteralPath $unins.FullName
Run-Setup $cReceipt 'uninstall' $false
if (!(Test-Path -LiteralPath $key) -or !(Test-Path -LiteralPath $extra) -or (Hash $canary) -ne $keep) { throw 'Rejected uninstall changed data' }
Run-Setup $cReceipt 'backup-uninstaller' $false
Run-Setup $cReceipt 'restore-uninstaller'
if ((Hash $log) -ne $logOriginal -or (Hash $unins.FullName) -ne $uninsOriginal) { throw 'Uninstaller recovery byte mismatch' }
[IO.File]::WriteAllText((Join-Path $install 'AFLauncher.exe'),'broken before uninstall')
[IO.File]::WriteAllText($worker,'broken before uninstall')
Run-Setup $cReceipt 'uninstall'

for($j=0;$j -lt 60 -and ((Test-Path -LiteralPath (Join-Path $install 'AFLauncher.exe')) -or (Test-Path -LiteralPath $key) -or (Test-Path -LiteralPath $arp) -or (Test-Path -LiteralPath $desktop) -or (Test-Path -LiteralPath $menu));$j++){Start-Sleep -Seconds 1}
foreach($path in @((Join-Path $install 'AFLauncher.exe'),$key,$arp,$desktop,$menu)){if(Test-Path -LiteralPath $path){throw 'Owned registration remains'}}
if((Hash $canary) -ne $keep -or [IO.File]::ReadAllText($extra) -ne 'unrelated canary' -or !(Test-Path -LiteralPath (Join-Path $managed ('versions\0.2.0\'+$p.exe)))){throw 'Uninstall lost data/version'}
Write-Host "Own-use signed offline Setup install/independent repair/update/reinstall/rollback/uninstall and data preservation PASS; Setup bytes=$($r.setup.size)"
