# AF-Windows local evaluation certificate. No trust store changes.
[CmdletBinding(SupportsShouldProcess=$true,ConfirmImpact='High')]
param(
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9 ._-]{0,63}$')][string]$Label = 'App Factory Local Development',
    [ValidateRange(1,3)][int]$Years = 2
)
$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT') { throw 'Windows only' }
$subject = "CN=$Label"
if (!$PSCmdlet.ShouldProcess("Cert:\CurrentUser\My; $subject",'Create a local-only, non-exportable code-signing key (not trusted automatically)')) { return }
$cert = New-SelfSignedCertificate -Type CodeSigningCert -Subject $subject -FriendlyName "AF-Windows local: $Label" -CertStoreLocation 'Cert:\CurrentUser\My' -KeyAlgorithm RSA -KeyLength 3072 -HashAlgorithm SHA256 -KeyExportPolicy NonExportable -NotAfter (Get-Date).AddYears($Years)
[pscustomobject]@{
    Scope = 'LocalEvaluationOnly'
    Subject = $cert.Subject
    Thumbprint = $cert.Thumbprint
    Expires = $cert.NotAfter
    TrustedAutomatically = $false
}
