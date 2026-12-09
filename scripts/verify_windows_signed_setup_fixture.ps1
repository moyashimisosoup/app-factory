# Disposable hosted runner only: actual signed fixture Setup, never a production release.
$ErrorActionPreference='Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') { throw 'Hosted fixture runner required' }
Set-Location (Join-Path $PSScriptRoot '..')
$root=Join-Path $env:RUNNER_TEMP ('af-signed-setup-'+[guid]::NewGuid().ToString('N'))
$raw=Join-Path $root 'raw'
$setupRaw=Join-Path $root 'setup-raw'
$png=Join-Path $root 'png'
New-Item -ItemType Directory -Path $raw,$setupRaw,$png -Force | Out-Null
$ico=Join-Path $root 'Sample.ico'
# Use a separate Python source file instead of shell-escaped Python literals.
python scripts/create_signed_setup_icon_fixture.py $png $ico (Join-Path $root 'profile.json')
if ($LASTEXITCODE -ne 0 -or !(Test-Path -LiteralPath $ico)) { throw 'Fixture input creation failed' }
$app='af-build-pipeline-fixture'
$version='0.2.0'
$profile=Join-Path $root 'profile.json'
$csc=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$cs=Join-Path $root 'Sample.cs'
'[assembly: System.Reflection.AssemblyFileVersion("0.2.0.0")] public static class Sample { public static int Main() { return 0; } }' | Set-Content -LiteralPath $cs -Encoding ascii
& $csc /nologo /target:exe "/win32icon:$ico" "/out:$raw\Sample.exe" $cs
if ($LASTEXITCODE -ne 0) { throw 'Iconic application compile failed' }
$cert=& "$PSScriptRoot\New-AFLocalSigningCertificate.ps1" -Label 'AF integrated setup fixture' -Years 1 -Confirm:$false
function Sign-Fixture([string]$from,[string]$filename,[string]$to) {
    $plan=Join-Path $root ([guid]::NewGuid().ToString('N')+'.json')
    @{app_id=$app;version=$version;files=@(@{name=$filename;sha256=(Get-FileHash -LiteralPath (Join-Path $from $filename)).Hash})} | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $plan -Encoding utf8
    $r=& "$PSScriptRoot\Invoke-AFLocalBuildSigning.ps1" -AppId $app -Version $version -BuildRoot $from -ReviewedHashes $plan -CertificateThumbprint $cert.Thumbprint -OutputDirectory $to -OwnReviewedBuild -Confirm:$false
    $receipt=Get-Content -LiteralPath $r.Receipt -Raw | ConvertFrom-Json
    if ($receipt.production_eligible -ne $false -or $receipt.publication_authorized -ne $false -or $receipt.files.Count -ne 1) { throw 'Unexpected receipt' }
    $file=Join-Path $to $filename
    if ((Get-FileHash -LiteralPath $file).Hash -ne $receipt.files[0].output_sha256) { throw 'Signed file changed' }
    return $file
}
$appSigned=Sign-Fixture $raw 'Sample.exe' (Join-Path $root 'app-signed')
$appHash=(Get-FileHash -LiteralPath $appSigned).Hash
$iss=Join-Path $root 'fixture.iss'
python scripts/render_windows_installer.py $profile $iss
if ($LASTEXITCODE -ne 0) { throw 'Installer render failed' }
$iscc=Join-Path ([Environment]::GetEnvironmentVariable('ProgramFiles(x86)')) 'Inno Setup 6\ISCC.exe'
if (!(Test-Path -LiteralPath $iscc)) { throw 'Inno Setup 6 missing' }
$payload=Split-Path -Parent $appSigned
& $iscc "/DPublishDir=$payload" "/DOutputDirPath=$setupRaw" "/DSetupIconPath=$ico" $iss
if ($LASTEXITCODE -ne 0) { throw 'Setup compilation failed' }
$setupName="$app-Setup.exe"
$setup=Sign-Fixture $setupRaw $setupName (Join-Path $root 'setup-signed')
$setupHash=(Get-FileHash -LiteralPath $setup).Hash
if ((Get-FileHash -LiteralPath $appSigned).Hash -ne $appHash) { throw 'Signed application changed during Setup build' }
$allow=Join-Path $root 'production-allowlist.json'
ConvertTo-Json -InputObject @($setupName) | Set-Content -LiteralPath $allow -Encoding utf8
# Production gate requires PowerShell 7. Run its original implementation in that
# runtime; a crash or missing parameter is NOT a successful policy rejection.
$gate=Join-Path $PSScriptRoot 'verify_windows_signatures.ps1'
$gateRoot=Split-Path -Parent $setup
$gateOut=Join-Path $root 'gate.stdout.txt'
$gateErr=Join-Path $root 'gate.stderr.txt'
$pwsh=(Get-Command pwsh -CommandType Application -ErrorAction Stop).Source
$gateProcess=Start-Process -FilePath $pwsh -ArgumentList @('-NoProfile','-NonInteractive','-File',('"'+$gate+'"'),'-Root',('"'+$gateRoot+'"'),'-Allowlist',('"'+$allow+'"'),'-ExpectedSignerSha256',('0'*64)) -RedirectStandardOutput $gateOut -RedirectStandardError $gateErr -PassThru
if (!$gateProcess.WaitForExit(30000)) { $gateProcess.Kill(); throw 'Production signature gate timeout' }
if ($gateProcess.ExitCode -eq 0 -or (Get-Content -LiteralPath $gateErr -Raw) -notlike '*Missing valid timestamped Authenticode signature*') { throw 'Expected explicit production trust policy rejection' }
$target=Join-Path $env:LOCALAPPDATA "Programs\$app"
$data=Join-Path $env:LOCALAPPDATA "$app\data"
$menu=Join-Path ([Environment]::GetFolderPath('Programs')) "$app\$app.lnk"
$desktop=Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) "$app.lnk"
$key="HKCU:\Software\AppFactoryApps\$app"
foreach ($p in @($target,$data,$menu,$desktop,$key)) { if (Test-Path -LiteralPath $p) { throw 'Fixture collision' } }
New-Item -ItemType Directory -Path $data -Force | Out-Null
$canary=Join-Path $data 'fixture-only.txt'
Set-Content -LiteralPath $canary 'FICTIONAL DATA'
$canaryHash=(Get-FileHash -LiteralPath $canary).Hash
function Run-Fixture([string]$path,[string[]]$arguments,[int]$timeout=120000) {
    $p=Start-Process -FilePath $path -ArgumentList $arguments -PassThru
    if (!$p.WaitForExit($timeout)) { $p.Kill(); throw 'Fixture process timeout' }
    if ($p.ExitCode -ne 0) { throw "Fixture process failed: $($p.ExitCode)" }
}
Run-Fixture $setup @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/LANG=japanese',('/DIR="'+$target+'"'),'/TASKS="desktopicon"')
$installed=Join-Path $target 'Sample.exe'
if ((Get-FileHash -LiteralPath $installed).Hash -ne $appHash) { throw 'Installed signed bytes differ' }
if ((Get-AuthenticodeSignature -LiteralPath $installed).SignerCertificate.Thumbprint -ne $cert.Thumbprint) { throw 'Installed signer mismatch' }
foreach ($link in @($menu,$desktop)) {
    if (!(Test-Path -LiteralPath $link)) { throw 'Missing shortcut' }
    $l=(New-Object -ComObject WScript.Shell).CreateShortcut($link)
    if ($l.TargetPath -ne $installed) { throw 'Wrong shortcut target' }
}
$p=Start-Process -FilePath $installed -PassThru
if (!$p.WaitForExit(30000) -or $p.ExitCode -ne 0) { throw 'Installed application failed' }
$unins=Get-ChildItem -LiteralPath $target -Filter 'unins*.exe' | Select-Object -First 1
if (!$unins) { throw 'Uninstaller missing' }
Run-Fixture $unins.FullName @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART')
for ($i=0;$i -lt 20 -and (Test-Path -LiteralPath $installed);$i++) { Start-Sleep -Seconds 1 }
foreach ($p in @($installed,$menu,$desktop,$key)) { if (Test-Path -LiteralPath $p) { throw 'Uninstall left owned item' } }
if ((Get-FileHash -LiteralPath $canary).Hash -ne $canaryHash -or (Get-FileHash -LiteralPath $setup).Hash -ne $setupHash) { throw 'Data or Setup changed' }
Write-Host 'Integrated local fixture: ICO -> EXE -> sign -> Setup -> sign -> production reject -> install exact bytes -> launch -> uninstall / data preservation PASS'
