# Hosted fixture: compile compact native executable and check real negative signature.
$ErrorActionPreference='Stop'
$root=Join-Path $env:RUNNER_TEMP 'af-small-bootstrap'
New-Item -ItemType Directory -Path $root | Out-Null
$payload=Join-Path $env:RUNNER_TEMP 'af-fixed-setup\dist\Sample-Setup.exe'
$config=Join-Path $root 'config.json'
@{schema_version=1;app_id='sample-fixed-setup';display_name='架空アプリ';owner='example-owner';repo='example-app';tag='setup-v0.2.0-preview';asset='sample-fixed-setup-controller-Setup.exe';size=(Get-Item -LiteralPath $payload).Length;sha256=(Get-FileHash -LiteralPath $payload).Hash.ToLowerInvariant();signer_sha256=('0'*64)} | ConvertTo-Json | Set-Content -LiteralPath $config -Encoding utf8NoBOM
$src=Join-Path $root 'Setup.cs'
python scripts/render_windows_bootstrap.py --config $config --output $src
if ($LASTEXITCODE -ne 0) { throw 'Native bootstrap render failed' }
$csc=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$gate=(Resolve-Path -LiteralPath 'scripts/verify_windows_signatures.ps1').Path
$exe=Join-Path $root 'Setup.exe'
$test=Join-Path $root 'Setup-fixture.exe'
foreach ($target in @($exe,$test)) {
    $flags=@('/nologo','/target:winexe','/platform:x64','/optimize+','/r:System.dll','/r:System.Drawing.dll','/r:System.Windows.Forms.dll',"/resource:$gate,verify_windows_signatures.ps1","/out:$target")
    if ($target -eq $test) { $flags+= '/define:AF_FIXTURE' }
    & $csc @flags $src
    if ($LASTEXITCODE -ne 0) { throw 'Native bootstrap compile failed' }
}
function Expect-Exit([string]$path,[string[]]$arguments,[int]$expected) {
    $p=Start-Process -FilePath $path -ArgumentList $arguments -PassThru
    if (!$p.WaitForExit(240000)) { $p.Kill(); throw 'Native bootstrap timeout' }
    if ($p.ExitCode -ne $expected) { throw "Unexpected native bootstrap exit: $($p.ExitCode) expected $expected" }
}
Expect-Exit $exe @('--smoke') 0
Expect-Exit $exe @('--fixture-verify',('"'+$payload+'"')) 2
Expect-Exit $test @('--fixture-verify',('"'+$payload+'"')) 3
$bad=Join-Path $root 'changed.exe'
Set-Content -LiteralPath $bad 'changed'
Expect-Exit $test @('--fixture-verify',('"'+$bad+'"')) 2
if ((Get-Item -LiteralPath $exe).Length -gt 1048576) { throw 'Native bootstrap exceeds one MiB' }
Write-Host "Native bootstrap smoke / exact-byte gate / unsigned PE rejection PASS; bytes=$((Get-Item -LiteralPath $exe).Length)"
