# Só no GitHub Actions: sobe um MySQL provisório (o mesmo que vai no instalador) e cria o .env dos testes.
$ErrorActionPreference = "Stop"
if (-not $env:GITHUB_ACTIONS) { throw "Este script é só para o GitHub Actions: ele sobrescreve o back-end\.env." }
$raiz = Split-Path $PSScriptRoot
$versao = [regex]::Match((Get-Content "$PSScriptRoot\empacotar.ps1" -Raw), 'VERSAO_MYSQL = "([\d.]+)"').Groups[1].Value
$nome = "mysql-$versao-winx64"
$baixados = "$PSScriptRoot\baixados"
New-Item -ItemType Directory -Force $baixados | Out-Null
foreach ($pasta in "Downloads/MySQL-8.4", "archives/mysql-8.4") {
    & curl.exe --fail --location --silent --show-error --retry 3 --output "$baixados\$nome.zip" "https://cdn.mysql.com/$pasta/$nome.zip"
    if ($LASTEXITCODE -eq 0) { break }
}
if ($LASTEXITCODE -ne 0) { throw "Não consegui baixar o MySQL $versao" }
& tar.exe -xf "$baixados\$nome.zip" -C $baixados
$mysql = "$baixados\$nome"
$dados = "$env:RUNNER_TEMP\mysql-testes"
& "$mysql\bin\mysqld.exe" --no-defaults "--datadir=$dados" --initialize-insecure
if ($LASTEXITCODE -ne 0) { throw "mysqld --initialize falhou" }
Start-Process "$mysql\bin\mysqld.exe" -WindowStyle Hidden -ArgumentList "--no-defaults", "--datadir=$dados", "--port=3316", "--mysqlx=OFF", "--bind-address=127.0.0.1"
$sql = (Get-Content "$raiz\back-end\criar-bancos.sql" -Raw).Replace("TROQUE_A_SENHA", "testes")
foreach ($i in 1..60) {
    $ErrorActionPreference = "Continue"
    $sql | & "$mysql\bin\mysql.exe" --no-defaults -h 127.0.0.1 -P 3316 -u root 2>$null
    if ($LASTEXITCODE -eq 0) { break }
    Start-Sleep 1
}
if ($LASTEXITCODE -ne 0) { throw "O MySQL dos testes não subiu" }
$env_ = (Get-Content "$raiz\back-end\.env.example" -Raw).Replace("USUARIO:SENHA@localhost:3306", "pam_agro:testes@127.0.0.1:3316")
$env_ = $env_.Replace("JWT_SECRET=", "JWT_SECRET=" + [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N"))
[IO.File]::WriteAllText("$raiz\back-end\.env", $env_, (New-Object Text.UTF8Encoding $false))
"PAM_MYSQL=$mysql" | Out-File $env:GITHUB_ENV -Append -Encoding utf8
"$mysql\bin" | Out-File $env:GITHUB_PATH -Append -Encoding utf8
