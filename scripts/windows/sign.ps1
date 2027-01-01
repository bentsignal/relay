# Signs files with Azure Artifact Signing, through SignTool and Microsoft's Dlib:
#   powershell -File scripts/windows/sign.ps1 -Path FILE [FILE ...]
# pack.sh runs it once `git config relay.sign` names it, as .github/workflows/windows.yml does. It reads the
# signing login from the environment (AZURE_TENANT_ID, AZURE_CLIENT_ID, AZURE_CLIENT_SECRET) and the account
# from RELAY_SIGNING_ENDPOINT, RELAY_SIGNING_ACCOUNT and RELAY_SIGNING_PROFILE; RELAY_SIGNING_DLIB is the
# path of Azure.CodeSigning.Dlib.dll. Files that already carry a valid signature (Microsoft's, usbip-win2's)
# are left alone. It prints no name, account or key.
param(
    [Parameter(Mandatory)][string[]]$Path,
    # pack.sh asks signers not to reuse earlier signatures; this one never does.
    [switch]$NoCache
)
$ErrorActionPreference = 'Stop'

foreach ($name in 'AZURE_TENANT_ID', 'AZURE_CLIENT_ID', 'AZURE_CLIENT_SECRET', 'RELAY_SIGNING_ENDPOINT',
        'RELAY_SIGNING_ACCOUNT', 'RELAY_SIGNING_PROFILE', 'RELAY_SIGNING_DLIB') {
    if (-not [Environment]::GetEnvironmentVariable($name)) { throw "Signing needs $name." }
}
$signtool = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\10.*\x64\signtool.exe" |
    Sort-Object { [version]$_.Directory.Parent.Name } | Select-Object -Last 1
if (-not $signtool) { throw 'No SignTool: it comes with the Windows SDK.' }

$toSign = @(foreach ($p in $Path) {
    $file = (Get-Item -LiteralPath $p).FullName
    if ((Get-AuthenticodeSignature -LiteralPath $file).Status -ne 'Valid') { $file }
})
if (-not $toSign.Count) { exit 0 }

# Only the login in the environment: no other way of signing in is tried.
$metadata = Join-Path ([IO.Path]::GetTempPath()) "relay-signing-$PID.json"
[ordered]@{
    Endpoint = $env:RELAY_SIGNING_ENDPOINT
    CodeSigningAccountName = $env:RELAY_SIGNING_ACCOUNT
    CertificateProfileName = $env:RELAY_SIGNING_PROFILE
    ExcludeCredentials = @('ManagedIdentityCredential', 'WorkloadIdentityCredential', 'SharedTokenCacheCredential',
        'VisualStudioCredential', 'VisualStudioCodeCredential', 'AzureCliCredential', 'AzurePowerShellCredential',
        'AzureDeveloperCliCredential', 'InteractiveBrowserCredential')
} | ConvertTo-Json | Set-Content -LiteralPath $metadata -Encoding ascii
try {
    $output = & $signtool.FullName sign /fd SHA256 /tr 'http://timestamp.acs.microsoft.com' /td SHA256 `
        /dlib $env:RELAY_SIGNING_DLIB /dmdf $metadata @toSign 2>&1
    if ($LASTEXITCODE -ne 0) {
        # SignTool's own lines only: the Dlib's name the account.
        $output | ForEach-Object { "$_" } | Where-Object { $_ -match '^(SignTool Error|Number of files)' } | Write-Host
        throw 'SignTool failed.'
    }
} finally {
    Remove-Item -LiteralPath $metadata -ErrorAction SilentlyContinue
}
foreach ($file in $toSign) {
    $status = (Get-AuthenticodeSignature -LiteralPath $file).Status
    if ($status -ne 'Valid') { throw "$(Split-Path -Leaf $file) is $status after signing." }
    Write-Host "Signed $(Split-Path -Leaf $file)"
}
