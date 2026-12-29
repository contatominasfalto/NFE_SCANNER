# Executar manualmente no Windows. Nenhuma credencial fica no arquivo ou no Git.
$ErrorActionPreference = 'Stop'

function Read-PrivateValue([string]$Prompt) {
    $secureValue = Read-Host $Prompt -AsSecureString
    $privatePointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureValue)
    try {
        return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($privatePointer)
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($privatePointer)
    }
}

function Save-UserVariable([string]$Name, [string]$Value) {
    if ([string]::IsNullOrWhiteSpace($Value)) { throw "O campo $Name precisa ser preenchido." }
    [Environment]::SetEnvironmentVariable($Name, $Value, 'User')
}

Write-Host 'Configuracao local PRU. Cole os valores do Render nos campos ocultos.'
Write-Host 'Os valores nao serao exibidos nem gravados em arquivos do projeto.'
$kmmUrl = Read-PrivateValue 'KMM_BASE_URL do servico minasfalto-kmm-gate'
$kmmUser = Read-PrivateValue 'KMM_USERNAME'
$kmmPass = Read-PrivateValue 'KMM_PASSWORD'
$gateHost = Read-PrivateValue 'POSTGRES_HOST do Gate (endereco externo acessivel por este computador)'
$gateUser = Read-PrivateValue 'POSTGRES_USER do Gate'
$gatePass = Read-PrivateValue 'POSTGRES_PASSWORD do Gate'
$testUrl = Read-PrivateValue 'External Database URL do nfe-scanner-dev-db (banco nfe_scanner_dev)'
$renderKey = Read-PrivateValue 'RENDER_API_KEY (opcional; Enter para nao configurar)'

$parsedKmm = [Uri]$kmmUrl
if ($parsedKmm.Scheme -ne 'https') { throw 'KMM_BASE_URL precisa usar HTTPS.' }
if ($gateHost -notmatch '^[a-zA-Z0-9.-]+$') { throw 'Informe somente o hostname externo do banco Gate.' }
if ($testUrl -notmatch '^postgres(?:ql)?://.+/nfe_scanner_dev(?:\?.*)?$') {
    throw 'A conexao de homologacao precisa apontar para nfe_scanner_dev.'
}
$encodedGateUser = [Uri]::EscapeDataString($gateUser)
$encodedGatePass = [Uri]::EscapeDataString($gatePass)
$sourceUrl = "postgresql://${encodedGateUser}:${encodedGatePass}@${gateHost}:5432/minasfalto_kmm_gate?sslmode=require"

Save-UserVariable 'KMM_BASE_URL' $kmmUrl
Save-UserVariable 'KMM_USERNAME' $kmmUser
Save-UserVariable 'KMM_PASSWORD' $kmmPass
Save-UserVariable 'KMM_GATE_SOURCE_DATABASE_URL' $sourceUrl
Save-UserVariable 'NFE_SCANNER_TEST_DATABASE_URL' $testUrl
if (-not [string]::IsNullOrWhiteSpace($renderKey)) { Save-UserVariable 'RENDER_API_KEY' $renderKey }

$kmmPass = $null; $gatePass = $null; $sourceUrl = $null; $testUrl = $null; $renderKey = $null
Write-Host 'Variaveis de usuario configuradas. Avise ao Codex que estao prontas.'
Write-Host 'O script nao conectou ao banco e nao alterou o Render.'
