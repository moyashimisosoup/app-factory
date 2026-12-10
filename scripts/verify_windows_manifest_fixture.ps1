# In-memory, isolated self-signed fixture; no changes to Windows trust stores.
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Security.Cryptography.Pkcs
$root=Join-Path $env:RUNNER_TEMP 'af-manifest-signature-fixture'
New-Item -ItemType Directory -Path $root | Out-Null
$manifest=Join-Path $root 'manifest.json'
$signature=Join-Path $root 'manifest.p7s'
[IO.File]::WriteAllBytes($manifest,[Text.Encoding]::UTF8.GetBytes('{"fictional":"manifest"}'))
$rsa=[Security.Cryptography.RSA]::Create(2048)
try {
    $request=[Security.Cryptography.X509Certificates.CertificateRequest]::new('CN=AF ephemeral fixture',$rsa,[Security.Cryptography.HashAlgorithmName]::SHA256,[Security.Cryptography.RSASignaturePadding]::Pkcs1)
    $oids=[Security.Cryptography.OidCollection]::new()
    [void]$oids.Add([Security.Cryptography.Oid]::new('1.3.6.1.5.5.7.3.3'))
    $request.CertificateExtensions.Add([Security.Cryptography.X509Certificates.X509EnhancedKeyUsageExtension]::new($oids,$true))
    $cert=$request.CreateSelfSigned([DateTimeOffset]::UtcNow.AddMinutes(-5),[DateTimeOffset]::UtcNow.AddHours(1))
    try {
        $bytes=[IO.File]::ReadAllBytes($manifest)
        $content=[Security.Cryptography.Pkcs.ContentInfo]::new($bytes)
        $cms=[Security.Cryptography.Pkcs.SignedCms]::new($content,$true)
        $signer=[Security.Cryptography.Pkcs.CmsSigner]::new($cert)
        $signer.IncludeOption=[Security.Cryptography.X509Certificates.X509IncludeOption]::EndCertOnly
        $cms.ComputeSignature($signer)
        $encoded=$cms.Encode()
        [IO.File]::WriteAllBytes($signature,$encoded)
        $pin=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($cert.RawData))
        # Verify the same real CMS through the built-in Windows runtime.
        $native=Join-Path ([Environment]::SystemDirectory) 'WindowsPowerShell\v1.0\powershell.exe'
        $gate=Join-Path $PSScriptRoot 'verify_windows_manifest.ps1'
        function NativeReject([string]$expectedPin,[string]$expectedMessage) {
            $PSNativeCommandUseErrorActionPreference=$false
            $output=(& $native -NoProfile -NonInteractive -File $gate -Manifest $manifest -Signature $signature -ExpectedSignerSha256 $expectedPin 2>&1 | Out-String)
            if ($LASTEXITCODE -eq 0 -or $output -notlike "*$expectedMessage*") {
                throw "Built-in Windows CMS did not reject for the expected reason: $output"
            }
        }
        NativeReject ('0'*64) 'Unexpected manifest signing certificate'
        NativeReject $pin 'chain is not trusted'
        # Prove a real detached cryptographic signature is valid in isolation.
        $test=[Security.Cryptography.Pkcs.SignedCms]::new([Security.Cryptography.Pkcs.ContentInfo]::new($bytes),$true)
        $test.Decode($encoded);$test.CheckSignature($true)
        $rejected=$false
        try { ./scripts/verify_windows_manifest.ps1 -Manifest $manifest -Signature $signature -ExpectedSignerSha256 ('0'*64) }
        catch { if ($_.Exception.Message -notlike '*Unexpected manifest signing certificate*') { throw };$rejected=$true }
        if (!$rejected) { throw 'Incorrect signer pin accepted' }
        $rejected=$false
        try { ./scripts/verify_windows_manifest.ps1 -Manifest $manifest -Signature $signature -ExpectedSignerSha256 $pin }
        catch { if ($_.Exception.Message -notlike '*chain is not trusted*') { throw };$rejected=$true }
        if (!$rejected) { throw 'Untrusted self-signed certificate accepted' }
        [IO.File]::WriteAllBytes($manifest,[Text.Encoding]::UTF8.GetBytes('{"fictional":"changed"}'))
        NativeReject $pin 'Manifest cryptographic signature verification failed'
        $bad=[Security.Cryptography.Pkcs.SignedCms]::new([Security.Cryptography.Pkcs.ContentInfo]::new([IO.File]::ReadAllBytes($manifest)),$true)
        $bad.Decode($encoded)
        $rejected=$false
        try {$bad.CheckSignature($true)} catch {$rejected=$true}
        if (!$rejected) { throw 'Modified manifest accepted' }
        Write-Host 'Detached CMS cryptographic fixture / wrong signer / untrusted chain / modified bytes: PASS'
    } finally {$cert.Dispose()}
} finally {$rsa.Dispose()}

# All assertions above passed. Native negative cases deliberately returned nonzero;
# do not propagate their expected exit code as the fixture's exit code.
exit 0
