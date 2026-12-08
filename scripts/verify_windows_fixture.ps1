# Hosted Windows fixture only, no real app or user data.
$ErrorActionPreference = 'Stop'
$root = Join-Path $env:RUNNER_TEMP 'af-windows-fixture'
New-Item -ItemType Directory -Path $root -ErrorAction Stop | Out-Null
$payload = New-Item -ItemType Directory -Path (Join-Path $root 'payload')
$out = New-Item -ItemType Directory -Path (Join-Path $root 'out')
# Compile a harmless executable with the Windows PowerShell .NET Framework compiler.
$src = '[assembly: System.Reflection.AssemblyFileVersion("0.2.0.0")] public class Sample { public static int Main(string[] args) { return 0; } }'
$cs = Join-Path $root 'Sample.cs'
Set-Content -LiteralPath $cs -Value $src -Encoding UTF8
$csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
& $csc /nologo /target:exe "/out:$($payload.FullName)\Sample.exe" $cs
if ($LASTEXITCODE -ne 0) { throw 'Fixture compile failed' }
$iss=Join-Path $root 'fixture.iss'
python scripts/render_windows_installer.py templates/windows-distribution/app-dist.example.json $iss
if ($LASTEXITCODE -ne 0) { throw 'Render failed' }
$iscc=Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 6\ISCC.exe'
if (!(Test-Path $iscc)) { throw 'Inno Setup 6 unavailable; no automatic tool install' }
& $iscc "/DPublishDir=$($payload.FullName)" "/DOutputDirPath=$($out.FullName)" $iss
if ($LASTEXITCODE -ne 0) { throw 'Fixture installer compile failed' }
$setup=Join-Path $out.FullName 'sample-desktop-Setup.exe'
$target=Join-Path $env:LOCALAPPDATA 'Programs\sample-desktop-ci'
$data=Join-Path $env:LOCALAPPDATA 'sample-desktop\data'
$occupied=Join-Path $env:LOCALAPPDATA 'Programs\sample-desktop-ci-occupied'
$key='HKCU:\Software\AppFactoryApps\sample-desktop'
$desktop=Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) 'sample-desktop.lnk'
$menu=Join-Path ([Environment]::GetFolderPath('Programs')) 'sample-desktop\sample-desktop.lnk'
$startup=Join-Path ([Environment]::GetFolderPath('Startup')) 'sample-desktop.lnk'
foreach ($p in @($target,$data,$occupied,$key,$desktop,$menu,$startup)) {
    if (Test-Path $p) { throw 'Fixture already exists' }
}
New-Item -ItemType Directory -Path $data,$occupied | Out-Null
$canary=Join-Path $data 'fictional.txt'
$outside=Join-Path $occupied 'unrelated.txt'
Set-Content $canary 'FICTIONAL DATA'
Set-Content $outside 'UNRELATED'
$h1=(Get-FileHash $canary).Hash; $h2=(Get-FileHash $outside).Hash
function Invoke-Setup([string]$dir,[bool]$ok,[string]$tasks='desktopicon,startup') {
    $p=Start-Process -FilePath $setup -ArgumentList @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/LANG=japanese',('/DIR="'+$dir+'"'),('/TASKS="'+$tasks+'"')) -PassThru
    if (!$p.WaitForExit(120000)) { $p.Kill(); throw 'Setup timeout' }
    if (($p.ExitCode -eq 0) -ne $ok) { throw "Unexpected setup exit: $($p.ExitCode)" }
}
Invoke-Setup $data $false
Invoke-Setup $occupied $false
Invoke-Setup $target $true
$exe=Join-Path $target 'Sample.exe'
if ((Get-ItemProperty $key).InstallDir -ne $target) { throw 'HKCU registration mismatch' }
foreach ($link in @($desktop,$menu,$startup)) {
    if (!(Test-Path $link)) { throw 'Missing shortcut' }
    $l=(New-Object -ComObject WScript.Shell).CreateShortcut($link)
    if ($l.TargetPath -ne $exe) { throw 'Wrong shortcut target' }
}
$p=Start-Process -FilePath $exe -PassThru
if (!$p.WaitForExit(30000) -or $p.ExitCode -ne 0) { throw 'Fixture executable failed' }
$junction=Join-Path $target 'unsafe-link'
New-Item -ItemType Junction -Path $junction -Target $occupied | Out-Null
Invoke-Setup $target $false
[IO.Directory]::Delete($junction)
Invoke-Setup $target $true 'desktopicon'
if (Test-Path $startup) { throw 'Deselected startup remains' }
if (!(Test-Path $desktop) -or !(Test-Path $menu)) { throw 'Owned shortcut disappeared' }
$unins=Get-ChildItem $target -Filter 'unins*.exe' | Select-Object -First 1
if (!$unins) { throw 'Uninstaller missing' }
$p=Start-Process -FilePath $unins.FullName -ArgumentList @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART') -PassThru
if (!$p.WaitForExit(120000) -or $p.ExitCode -ne 0) { throw 'Uninstall failed' }
for ($i=0;$i -lt 20 -and (Test-Path $exe);$i++) { Start-Sleep -Seconds 1 }
foreach ($p in @($exe,$desktop,$menu,$startup,$key)) { if (Test-Path $p) { throw 'Owned item remains' } }
if ((Get-FileHash $canary).Hash -ne $h1 -or (Get-FileHash $outside).Hash -ne $h2) { throw 'Canary changed' }
Write-Host 'Synthetic installer: install/shortcuts/launch/uninstall/data preservation PASS'
