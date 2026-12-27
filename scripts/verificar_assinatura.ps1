# Verifica assinatura Authenticode, identidade do signatário, cadeia e timestamp.
# Uso: .\scripts\verificar_assinatura.ps1 -Caminho .\DISTRIBUICAO\JH-Studio\JH-Studio.exe
# Não altera o arquivo nem instala certificados.
param(
    [Parameter(Mandatory = $true)]
    [string]$Caminho
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $Caminho -PathType Leaf)) {
    throw "Arquivo não encontrado: $Caminho"
}

$signature = Get-AuthenticodeSignature -LiteralPath $Caminho
Write-Host "Arquivo: $Caminho"
Write-Host "Status Authenticode: $($signature.Status)"
Write-Host "Mensagem: $($signature.StatusMessage)"
if ($signature.SignerCertificate) {
    $cert = $signature.SignerCertificate
    Write-Host "Signatário: $($cert.Subject)"
    Write-Host "Emissor: $($cert.Issuer)"
    Write-Host "Thumbprint: $($cert.Thumbprint)"
    Write-Host "Válido de: $($cert.NotBefore.ToString('u')) até $($cert.NotAfter.ToString('u'))"
    $chain = New-Object System.Security.Cryptography.X509Certificates.X509Chain
    $chain.ChainPolicy.RevocationMode = [System.Security.Cryptography.X509Certificates.X509RevocationMode]::Online
    $chainBuilt = $chain.Build($cert)
    Write-Host "Cadeia construída: $chainBuilt"
    foreach ($element in $chain.ChainElements) {
        Write-Host "  Cadeia: $($element.Certificate.Subject)"
    }
}
else {
    Write-Host "Signatário: nenhum (arquivo não assinado)"
}
if ($signature.TimeStamperCertificate) {
    Write-Host "Timestamp (RFC 3161): $($signature.TimeStamperCertificate.Subject)"
    Write-Host "Timestamp válido até: $($signature.TimeStamperCertificate.NotAfter.ToString('u'))"
}
else {
    Write-Host "Timestamp: nenhum"
}

$signTool = Get-Command "signtool.exe" -ErrorAction SilentlyContinue
if ($signTool) {
    Write-Host "`nSaída detalhada do SignTool:"
    & $signTool.Source verify /pa /v $Caminho
}
else {
    Write-Host "`nSignTool não disponível; verificação feita apenas com Get-AuthenticodeSignature."
}

if ($signature.Status -eq "Valid") { exit 0 }
exit 2
