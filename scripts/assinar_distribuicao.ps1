# Assina um executável do JH Studio com Authenticode (SHA-256 + timestamp RFC 3161).
#
# Uso futuro, COM certificado de assinatura de código legítimo já obtido:
#   .\scripts\assinar_distribuicao.ps1 -Caminho .\DISTRIBUICAO\JH-Studio\JH-Studio.exe -Thumbprint <SHA1_DO_CERTIFICADO>
#   ou com arquivo PFX: -Caminho ... -Pfx .\certificado.pfx -PfxPassword (Get-Content .\senha.txt)
#
# Requisitos: Windows SDK com signtool.exe (ou caminho em -SignTool) e um
# certificado de code signing confiável (OV/EV, Microsoft Artifact Signing via
# integração, ou certificado SignPath). Certificado autoassinado NÃO deve ser
# usado na distribuição pública.
#
# Este script NÃO instala certificados, NÃO baixa ferramentas e NÃO usa UPX.
param(
    [Parameter(Mandatory = $true)]
    [string]$Caminho,
    [string]$Thumbprint = $env:JH_STUDIO_SIGN_CERT_THUMBPRINT,
    [string]$Pfx = $env:JH_STUDIO_SIGN_PFX,
    [string]$PfxPassword = $env:JH_STUDIO_SIGN_PFX_PASSWORD,
    [string]$SignTool = "",
    [string]$TimestampUrl = "http://timestamp.digicert.com",
    [switch]$SomenteSimulacao
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $Caminho -PathType Leaf)) {
    throw "Arquivo não encontrado: $Caminho"
}

function Find-SignTool {
    param([string]$Explicit)
    if ($Explicit -and (Test-Path -LiteralPath $Explicit -PathType Leaf)) { return $Explicit }
    $command = Get-Command "signtool.exe" -ErrorAction SilentlyContinue
    if ($command) { return $command.Source }
    $roots = @(
        "${env:ProgramFiles(x86)}\Windows Kits\10\bin",
        "$env:ProgramFiles\Windows Kits\10\bin"
    )
    foreach ($root in $roots) {
        if (Test-Path -LiteralPath $root) {
            $found = Get-ChildItem -LiteralPath $root -Recurse -Filter "signtool.exe" -ErrorAction SilentlyContinue |
                Where-Object { $_.FullName -match "\\x64\\signtool\.exe$" } |
                Sort-Object FullName -Descending |
                Select-Object -First 1
            if ($found) { return $found.FullName }
        }
    }
    return $null
}

$signToolPath = Find-SignTool -Explicit $SignTool
if (-not $signToolPath) {
    throw "SignTool não encontrado. Instale o Windows SDK (Componente 'Windows SDK Signing Tools') ou informe -SignTool <caminho>. Nenhuma assinatura foi aplicada."
}

if (-not $Thumbprint -and -not $Pfx) {
    throw "Informe um certificado confiável com -Thumbprint ou -Pfx. Um certificado autoassinado não deve assinar a distribuição pública. Nenhuma assinatura foi aplicada."
}

$arguments = @("sign", "/fd", "SHA256", "/tr", $TimestampUrl, "/td", "SHA256")
$certificateDescription = ""
if ($Thumbprint) {
    $arguments += @("/sha1", $Thumbprint)
    $certificateDescription = "certificado no repositório do usuário (thumbprint $Thumbprint)"
}
else {
    $arguments += @("/f", $Pfx)
    if ($PfxPassword) { $arguments += @("/p", $PfxPassword) }
    $certificateDescription = "arquivo PFX $Pfx"
}
$arguments += $Caminho

if ($SomenteSimulacao) {
    Write-Host "Simulação (nenhuma alteração será feita):"
    Write-Host "  $signToolPath $($arguments -join ' ')"
    exit 0
}

Write-Host "Assinando $Caminho com SHA-256 e timestamp RFC 3161 ($TimestampUrl)..."
& $signToolPath @arguments
if ($LASTEXITCODE -ne 0) {
    throw "O SignTool retornou código $LASTEXITCODE. A assinatura não foi aplicada."
}

Write-Host "Verificando a assinatura e a cadeia de confiança..."
& $signToolPath verify /pa /v $Caminho
if ($LASTEXITCODE -ne 0) {
    throw "A verificação do SignTool falhou (código $LASTEXITCODE). Não publique este arquivo como assinado."
}

Write-Host "Assinatura Authenticode aplicada e verificada com $certificateDescription."
Write-Host "Lembrete: a reputação no SmartScreen depende do certificado e do histórico do arquivo; uma assinatura nova não elimina automaticamente avisos."
exit 0
