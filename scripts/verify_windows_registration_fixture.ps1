# Disposable Windows CI only; actual controller/registration wrapper, no real app payload.
$ErrorActionPreference='Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') { throw 'Hosted fixture required' }
$root=Join-Path $env:RUNNER_TEMP 'af-registration-fixture'
$payload=Join-Path $root 'payload'
$out=Join-Path $root 'out'
New-Item -ItemType Directory -Path $payload,$out -Force | Out-Null
$controller=Join-Path $payload 'AF-Online.exe'
Copy-Item -LiteralPath (Join-Path $env:RUNNER_TEMP 'af-fixed-setup\dist\Sample-Setup.exe') -Destination $controller
$hash=(Get-FileHash -LiteralPath $controller).Hash.ToLowerInvariant()
$iss=Join-Path $root 'wrapper.iss'
$guid='c4d413fc-c1a8-4e0c-a648-5dfbc76b514e'
$app=python scripts/render_windows_registration.py --config templates/windows-distribution/fixed-setup.example.json --payload $controller --output $iss --wrapper-guid $guid --reviewed-sha256 $hash
if ($LASTEXITCODE -ne 0 -or $app -notmatch '^af-eval-[0-9a-f]{24}$') { throw 'Wrapper render failed' }
$iscc=Join-Path ([Environment]::GetEnvironmentVariable('ProgramFiles(x86)')) 'Inno Setup 6\ISCC.exe'
& $iscc "/DPublishDir=$payload" "/DOutputDirPath=$out" $iss
if ($LASTEXITCODE -ne 0) { throw 'Wrapper compilation failed' }
$setup=Join-Path $out "$app-Setup.exe"
$target=Join-Path $env:LOCALAPPDATA "Programs\$app"
$entry=Join-Path $target 'AF-Online.exe'
$menu=Join-Path ([Environment]::GetFolderPath('Programs')) "$app\Launch.lnk"
$update=Join-Path ([Environment]::GetFolderPath('Programs')) "$app\Update.lnk"
$desktop=Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) "$app.lnk"
$key="HKCU:\Software\AppFactoryApps\$app"
$arp="HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{$guid}_is1"
$data=Join-Path $env:LOCALAPPDATA 'AppFactoryEvaluation\sample-fixed-setup'
foreach ($p in @($target,$menu,$update,$desktop,$key,$arp,$data)) { if (Test-Path -LiteralPath $p) { throw 'Fixture collision' } }
New-Item -ItemType Directory -Path $data -Force | Out-Null
$canary=Join-Path $data 'unrelated-data.txt'
Set-Content -LiteralPath $canary 'fictional data'
$canaryHash=(Get-FileHash -LiteralPath $canary).Hash
function Run-Checked([string]$exe,[string[]]$arguments) {
    $p=Start-Process -FilePath $exe -ArgumentList $arguments -PassThru
    if (!$p.WaitForExit(120000)) { $p.Kill(); throw 'Fixture process timeout' }
    if ($p.ExitCode -ne 0) { throw "Fixture process failed: $($p.ExitCode)" }
}
$argsSetup=@('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/LANG=japanese','/TASKS="desktopicon"')
Run-Checked $setup $argsSetup
if ((Get-FileHash -LiteralPath $entry).Hash.ToLowerInvariant() -ne $hash -or !(Test-Path -LiteralPath $arp)) { throw 'Installed controller or Apps registration mismatch' }
$shell=New-Object -ComObject WScript.Shell
$expected=@(
    @{Path=$menu; Arguments='--launch'}
    @{Path=$update; Arguments=''}
    @{Path=$desktop; Arguments='--launch'}
)
foreach ($item in $expected) {
    if (!(Test-Path -LiteralPath $item.Path)) { throw "Shortcut missing: $($item.Path)" }
    $link=$shell.CreateShortcut($item.Path)
    if ([string]::IsNullOrEmpty($link.TargetPath) -or [IO.Path]::GetFullPath($link.TargetPath) -ne [IO.Path]::GetFullPath($entry) -or [string]$link.Arguments -cne [string]$item.Arguments) {
        throw "Shortcut mismatch: $($item.Path); target=$($link.TargetPath); expected=$entry; arguments=[$($link.Arguments)]; expected=[$($item.Arguments)]"
    }
}
Run-Checked $entry @('--smoke')
Run-Checked $setup $argsSetup
$unins=Get-ChildItem -LiteralPath $target -Filter 'unins*.exe' | Select-Object -First 1
if (!$unins) { throw 'Uninstaller missing' }
Run-Checked $unins.FullName @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART')
for ($i=0;$i -lt 20 -and (Test-Path -LiteralPath $entry);$i++) { Start-Sleep -Seconds 1 }
foreach ($p in @($entry,$menu,$update,$desktop,$key,$arp)) { if (Test-Path -LiteralPath $p) { throw 'Owned registration remains' } }
if ((Get-FileHash -LiteralPath $canary).Hash -ne $canaryHash) { throw 'Canary changed' }
Write-Host "Fixed controller wrapper install/reinstall/shortcuts/Apps registration/uninstall/data retention PASS; bytes=$((Get-Item -LiteralPath $setup).Length)"
