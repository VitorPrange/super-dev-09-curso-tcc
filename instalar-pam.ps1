# Prepara o Pet Agro numa máquina nova, depois do "git clone". Rode UMA vez, na pasta do projeto:
#   .\instalar-pam.ps1
# Precisa ter instalado antes: Python 3.12+, Node 22+ e MySQL 8 (rodando, com a senha do root em mãos).
# Pode rodar de novo sem estragar nada: o que já está pronto é pulado.
$ErrorActionPreference = "Continue"  # os erros são conferidos pelo código de saída de cada passo
$raiz = $PSScriptRoot
$back = Join-Path $raiz "back-end"
$front = Join-Path $raiz "front-end"

function Passo($texto) { Write-Host ""; Write-Host "==> $texto" -ForegroundColor Cyan }
function Falhar($texto) { Write-Host ""; Write-Host "ERRO: $texto" -ForegroundColor Red; exit 1 }
function Tem($comando) { [bool](Get-Command $comando -ErrorAction SilentlyContinue) }

# 0. Programas necessários
Passo "Conferindo Python, Node e MySQL"
$python = if (Tem "py") { "py" } elseif (Tem "python") { "python" } else { $null }
if (-not $python) { Falhar "Python não encontrado. Instale o Python 3.12 ou mais novo (python.org) e marque 'Add to PATH'." }
if (-not (Tem "node") -or -not (Tem "npm")) { Falhar "Node não encontrado. Instale o Node 22 ou mais novo (nodejs.org)." }
$mysql = (Get-Command mysql -ErrorAction SilentlyContinue).Source
if (-not $mysql) {
    $achado = Get-ChildItem "C:\Program Files\MySQL\MySQL Server *\bin\mysql.exe" -ErrorAction SilentlyContinue | Select-Object -Last 1
    if ($achado) { $mysql = $achado.FullName }
}
Write-Host "Python: $(& $python --version)  ·  Node: $(node --version)  ·  MySQL: $(if ($mysql) { $mysql } else { 'cliente não encontrado' })"

# 1. Back-end: ambiente Python e bibliotecas
Passo "Back-end: ambiente Python e bibliotecas (pode levar alguns minutos)"
$py = Join-Path $back ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    if ($python -eq "py") { & py -3 -m venv (Join-Path $back ".venv") } else { & python -m venv (Join-Path $back ".venv") }
}
& $py -m pip install --upgrade pip --quiet
Push-Location $back
& $py -m pip install -r requirements.txt --quiet
Pop-Location
if ($LASTEXITCODE -ne 0) { Falhar "pip install falhou (veja a mensagem acima)." }

# 2. Banco de dados e arquivo .env
$env_ = Join-Path $back ".env"
if (Test-Path $env_) {
    Passo "Banco: o back-end\.env já existe, então os bancos já foram criados. Pulando."
} else {
    Passo "Banco: criando os bancos pam_agro e pam_agro_test e o usuário pam_agro"
    if (-not $mysql) { Falhar "Não achei o mysql.exe. Instale o MySQL 8 ou coloque a pasta bin dele no PATH." }
    if (-not (Get-NetTCPConnection -LocalPort 3306 -State Listen -ErrorAction SilentlyContinue)) {
        Falhar "O MySQL não está rodando na porta 3306. Inicie o MySQL e rode este script de novo."
    }
    $seguro = Read-Host "Senha do usuário root do MySQL" -AsSecureString
    $root = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($seguro))
    # Senha nova e aleatória para o usuário do Pet Agro (fica só no .env).
    $letras = [char[]]"abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    $senhaBanco = -join (1..24 | ForEach-Object { $letras | Get-Random })
    $sql = (Get-Content (Join-Path $back "criar-bancos.sql") -Raw).Replace("TROQUE_A_SENHA", $senhaBanco)
    $sql += "`nALTER USER 'pam_agro'@'localhost' IDENTIFIED BY '$senhaBanco';`nFLUSH PRIVILEGES;`n"
    $env:MYSQL_PWD = $root
    $sql | & $mysql -u root
    $codigo = $LASTEXITCODE
    Remove-Item Env:MYSQL_PWD
    if ($codigo -ne 0) { Falhar "Não deu para criar os bancos. Confira a senha do root." }

    $jwt = & $py -c "import secrets; print(secrets.token_urlsafe(48))"
    $texto = Get-Content (Join-Path $back ".env.example") -Raw
    $texto = $texto.Replace("USUARIO:SENHA@", "pam_agro:$senhaBanco@").Replace("JWT_SECRET=", "JWT_SECRET=$jwt")
    [IO.File]::WriteAllText($env_, $texto, (New-Object Text.UTF8Encoding $false))
    Write-Host "back-end\.env criado (senha do banco e chave do login gerados agora)."
}

# 3. Tabelas
Passo "Banco: criando as tabelas"
Push-Location $back
try {
    & $py -m alembic upgrade head
    if ($LASTEXITCODE -ne 0) { Falhar "alembic upgrade head falhou." }
    & $py -m alembic -x db=test upgrade head
    if ($LASTEXITCODE -ne 0) { Falhar "alembic upgrade head (banco de testes) falhou." }
} finally { Pop-Location }

# 4. Front-end
Passo "Front-end: npm install (pode levar alguns minutos)"
Push-Location $front
try {
    npm install
    if ($LASTEXITCODE -ne 0) { Falhar "npm install falhou." }
} finally { Pop-Location }

Write-Host ""
Write-Host "Pronto! Para abrir o Pet Agro: .\iniciar-pam.ps1" -ForegroundColor Green
Write-Host "Depois, em http://localhost:4200, clique em 'Criar conta'."
