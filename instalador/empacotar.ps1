# Gera o instalador do PAM Agro:   .\instalador\empacotar.ps1 -Versao 1.0.0
# Roda igual aqui e no GitHub Actions. Precisa de Python 3.12, Node 22+ e Inno Setup 6.
#   -MySql <pasta>      usa um MySQL 8.4 já instalado, em vez de baixar
#   -SemInstalador      para antes do Inno Setup (só os programas, em trabalho\programa)
param(
    [Parameter(Mandatory)][ValidatePattern('^\d{1,5}\.\d{1,5}\.\d{1,5}$')][string]$Versao,
    [string]$MySql = "",
    [switch]$SemInstalador
)
$ErrorActionPreference = "Stop"
$VERSAO_MYSQL = "8.4.9"  # trocar aqui atualiza o banco de todas as lojas na próxima versão: teste antes
$aqui = $PSScriptRoot
$raiz = Split-Path $aqui
$trabalho = Join-Path $aqui "trabalho"
$baixados = Join-Path $aqui "baixados"
$saida = Join-Path $aqui "saida"
$programa = Join-Path $trabalho "programa"

function Passo($texto) { Write-Host ""; Write-Host "==> $texto" -ForegroundColor Cyan }
function Rodar([string]$comando, [string[]]$argumentos) {
    # O PowerShell 5.1 trata texto no stderr como erro; o que vale é o código de saída.
    $ErrorActionPreference = "Continue"
    & $comando @argumentos
    if ($LASTEXITCODE -ne 0) { throw "$comando falhou (código $LASTEXITCODE)." }
}
function Baixar([string[]]$enderecos, [string]$destino) {
    if (Test-Path $destino) { return }
    New-Item -ItemType Directory -Force (Split-Path $destino) | Out-Null
    foreach ($endereco in $enderecos) {
        Write-Host "Baixando $endereco"
        & curl.exe --fail --location --silent --show-error --retry 3 --output "$destino.parcial" $endereco
        if ($LASTEXITCODE -eq 0) { Move-Item "$destino.parcial" $destino; return }
    }
    throw "Não consegui baixar $(Split-Path $destino -Leaf)."
}
function Conferir-Assinatura([string]$arquivo, [string]$empresa) {
    # Garante que o programa baixado é mesmo do fabricante e não foi alterado.
    $a = Get-AuthenticodeSignature $arquivo
    if ($a.Status -ne "Valid" -or $a.SignerCertificate.Subject -notlike "*O=*$empresa*") {
        throw "Assinatura inválida em ${arquivo}: $($a.Status) $($a.SignerCertificate.Subject)"
    }
}

if (Test-Path $trabalho) { Remove-Item $trabalho -Recurse -Force }
New-Item -ItemType Directory -Force $trabalho, $saida | Out-Null

Passo "Telas (Angular)"
Push-Location (Join-Path $raiz "front-end")
try {
    if ($env:CI -or -not (Test-Path node_modules)) { Rodar "npm.cmd" @("ci") }
    Rodar "npx.cmd" @("ng", "build", "--output-path", (Join-Path $trabalho "telas"))
} finally { Pop-Location }

Passo "Programas (PyInstaller)"
$py = Join-Path $aqui ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    if (Get-Command py -ErrorAction SilentlyContinue) { Rodar "py" @("-3.12", "-m", "venv", (Join-Path $aqui ".venv")) }
    else { Rodar "python" @("-m", "venv", (Join-Path $aqui ".venv")) }
}
Push-Location $aqui  # o requirements.txt aponta para ..\back-end
try { Rodar $py @("-m", "pip", "install", "--quiet", "--disable-pip-version-check", "-r", "requirements.txt") } finally { Pop-Location }
$env:PAM_VERSAO = $Versao
$env:PAM_TELAS = Join-Path $trabalho "telas\browser"
$env:PAM_ICONE = Join-Path $raiz "front-end\public\favicon.ico"
Rodar $py @("-m", "PyInstaller", (Join-Path $aqui "pam.spec"), "--noconfirm", "--log-level", "WARN",
    "--workpath", (Join-Path $trabalho "pyinstaller"), "--distpath", $trabalho)

Passo "Banco (MySQL $VERSAO_MYSQL)"
if (-not $MySql) {
    $nome = "mysql-$VERSAO_MYSQL-winx64"
    $zip = Join-Path $baixados "$nome.zip"
    Baixar @("https://cdn.mysql.com/Downloads/MySQL-8.4/$nome.zip", "https://cdn.mysql.com/archives/mysql-8.4/$nome.zip") $zip
    $MySql = Join-Path $baixados $nome
    if (-not (Test-Path "$MySql\LICENSE")) { Rodar "tar.exe" @("-xf", $zip, "-C", $baixados) }
}
$destino = Join-Path $programa "mysql"
New-Item -ItemType Directory -Force "$destino\bin", "$destino\lib\plugin" | Out-Null
foreach ($exe in "mysqld.exe", "mysql.exe", "mysqldump.exe") {
    Conferir-Assinatura "$MySql\bin\$exe" "Oracle"
    Copy-Item "$MySql\bin\$exe" "$destino\bin"
}
Get-ChildItem "$MySql\bin\*.dll" | Where-Object Name -NotMatch '^mysqlrouter|^mysqlharness|-debug\.dll$' | Copy-Item -Destination "$destino\bin"
Copy-Item "$MySql\lib\private" "$destino\lib" -Recurse
Copy-Item "$MySql\lib\plugin\component_reference_cache.dll" "$destino\lib\plugin"
Copy-Item "$MySql\share" $destino -Recurse
Copy-Item "$MySql\LICENSE" $destino

Passo "Conferindo os programas"
# Abre sem Python nem MySQL do computador no caminho: o que faltar no pacote aparece aqui, e não na loja.
$caminho = $env:PATH
$env:PATH = "$env:SystemRoot\System32"
$env:PAM_DADOS = Join-Path $trabalho "dados-de-teste"
try {
    Rodar "$destino\bin\mysqld.exe" @("--no-defaults", "--version")
    Rodar "$programa\PAMAgro-Suporte.exe" @("situacao")
} finally { $env:PATH = $caminho; Remove-Item Env:PAM_DADOS }
if ($SemInstalador) { Write-Host "Programas em $programa"; exit 0 }

Passo "Instalador (Inno Setup)"
$vc = Join-Path $baixados "vc_redist.x64.exe"
Baixar @("https://aka.ms/vc14/vc_redist.x64.exe") $vc
Conferir-Assinatura $vc "Microsoft Corporation"
$iscc = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw "Inno Setup 6 não encontrado (https://jrsoftware.org/isdl.php)." }
Rodar $iscc @("/Qp", "/DVersao=$Versao", (Join-Path $aqui "PAM-Agro.iss"))
$final = Get-Item (Join-Path $saida "Instalar-PAM-Agro-$Versao.exe")
Write-Host ""
Write-Host "Pronto: $($final.FullName) ($([math]::Round($final.Length / 1MB)) MB)" -ForegroundColor Green
