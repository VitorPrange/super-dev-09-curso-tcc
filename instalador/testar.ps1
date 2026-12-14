# Testa o instalador de verdade, como na loja: instalar, usar, atualizar, falhar, cair a energia, desinstalar.
# Só no GitHub Actions (instala serviço e programa no computador). Rode depois do empacotar.ps1.
param([Parameter(Mandatory)][string]$Versao)
$ErrorActionPreference = "Stop"
if (-not $env:GITHUB_ACTIONS) { throw "Este script instala e desinstala o Pet Agro no computador: só roda no GitHub Actions." }
$app = "$env:ProgramFiles\PAM Agro"
$dados = "$env:ProgramData\PAM Agro"
$interno = "$PSScriptRoot\trabalho\programa\_internal"
$env:PAM_SEM_JANELA = "1"
$conta = @{ nome = "Loja"; usuario = "loja"; email = "loja@exemplo.com"; senha = "senha-de-teste-1" }

$script:passo = "Preparação"
function Passo($t) { $script:passo = $t; Write-Host ""; Write-Host "==> $(Get-Date -Format HH:mm:ss) $t" -ForegroundColor Cyan }
# Qualquer falha vira um aviso na página da execução, que dá para ler sem entrar no GitHub.
function Avisar($t) {
    # O GitHub corta o aviso em 4096 letras: fica o fim, que é onde está o erro.
    if ($t.Length -gt 3000) { $t = "..." + $t.Substring($t.Length - 3000) }
    Write-Host "::error::$($t.Replace('%', '%25').Replace("`r", '').Replace("`n", '%0A'))"
}
trap {
    Avisar "[$script:passo] $_ (linha $($_.InvocationInfo.ScriptLineNumber), $($_.InvocationInfo.PositionMessage))"
    $logs = @("$dados\logs\suporte*.log", "$env:TEMP\instalar-*.log", "$dados\logs\pam*.log", "$dados\logs\mysql.log")
    foreach ($padrao in $logs) {
        $l = Get-ChildItem $padrao -ErrorAction SilentlyContinue | Sort-Object LastWriteTime | Select-Object -Last 1
        if ($l) { Avisar "$($l.Name)`n$((Get-Content $l.FullName -Tail 40 -Encoding utf8 -ErrorAction SilentlyContinue) -join "`n")" }
    }
    exit 1
}
function Confirmar($condicao, $texto) {
    if (-not $condicao) { throw "FALHOU: $texto" }
    Write-Host "  ok  $texto"
}
function Codigo($veio, $esperado, $texto) { Confirmar ($veio -eq $esperado) "$texto (código $veio)" }
function Rodar($arquivo, $argumentos) {
    # Sem -Wait: ele espera também os programas abertos pelo instalador, e o Pet Agro fica ligado.
    $p = Start-Process $arquivo -ArgumentList $argumentos -PassThru
    $null = $p.Handle  # sem isto o PowerShell perde o código de saída
    if (-not $p.WaitForExit(600000)) { throw "FALHOU: $(Split-Path $arquivo -Leaf) não terminou em 10 minutos" }
    $p.ExitCode
}
function Instalar($v) {
    Rodar "$PSScriptRoot\saida\Instalar-PAM-Agro-$v.exe" "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /LOG=`"$env:TEMP\instalar-$v.log`""
}
function Url { "http://127.0.0.1:$((Get-Content "$dados\porta.txt").Trim())/api" }
function Esperar-Pam($v) {
    foreach ($i in 1..120) {
        try { $s = Invoke-RestMethod "$(Url)/health" -TimeoutSec 3; if ($s.app -eq "pam-agro" -and $s.versao -eq $v) { return $true } } catch { }
        Start-Sleep 1
    }
    return $false
}
function Entra {
    try { [bool](Invoke-RestMethod "$(Url)/auth/login" -Method Post -Body @{ username = $conta.usuario; password = $conta.senha }).access_token }
    catch { $false }
}
function Gerar($v, [string[]]$migracoes) {
    # A "próxima versão": os mesmos programas com outro número e, se pedido, migrações a mais.
    Set-Content "$interno\versao.txt" $v -Encoding ascii -NoNewline
    Get-ChildItem "$interno\alembic\versions\teste_*.py" | Remove-Item
    $i = 0
    foreach ($m in $migracoes) { $i++; [IO.File]::WriteAllText("$interno\alembic\versions\teste_$i.py", $m) }
    $iscc = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
    & $iscc /Qp "/DVersao=$v" "$PSScriptRoot\PAM-Agro.iss"
    if ($LASTEXITCODE -ne 0) { throw "ISCC falhou" }
}
$ultima = (Get-ChildItem "$interno\alembic\versions\*.py" | ForEach-Object {
    $t = Get-Content $_.FullName -Raw
    [pscustomobject]@{ id = [regex]::Match($t, "(?m)^revision[^=]*=\s*['""]([0-9a-z]+)").Groups[1].Value
                       pai = [regex]::Match($t, "(?m)^down_revision[^=]*=\s*['""]([0-9a-z]+)").Groups[1].Value } })
$cabeca = ($ultima | Where-Object { $ultima.pai -notcontains $_.id }).id
Confirmar ($cabeca -is [string] -and $cabeca) "uma única última migração ($cabeca)"
function Migracao($id, $pai, $corpo) {
    "from alembic import op`nrevision = '$id'`ndown_revision = '$pai'`nbranch_labels = None`ndepends_on = None`n`ndef upgrade():`n    $corpo`n`ndef downgrade():`n    pass`n"
}

$boa = Migracao "aaaaaaaaaaa1" $cabeca "op.execute('CREATE TABLE teste_um (id INT)')"

Passo "Instalar com a porta 3307 ocupada por outro programa"
$outro = New-Object Net.Sockets.TcpListener ([Net.IPAddress]::Loopback), 3307
$outro.Start()
Codigo (Instalar $Versao) 0 "instalador terminou bem"
Confirmar (Esperar-Pam $Versao) "Pet Agro no ar"
$outro.Stop()
$servico = Get-CimInstance Win32_Service -Filter "Name='PAMAgroMySQL'"
Confirmar ($servico.State -eq "Running" -and $servico.StartMode -eq "Auto") "banco é um serviço que liga com o Windows"
$ids = @((Get-Process PAMAgro, mysqld).Id)
$abertas = Get-NetTCPConnection -State Listen | Where-Object { $ids -contains $_.OwningProcess -and $_.LocalAddress -notin "127.0.0.1", "::1" -and $_.LocalPort -notin 3316 }
$abertas = $abertas | Where-Object { (Get-Process -Id $_.OwningProcess).Path -like "$app*" }
Confirmar (-not $abertas) "nada aberto para a rede"
Confirmar (Test-Path "$env:ProgramData\Microsoft\Windows\Start Menu\Programs\StartUp\Pet Agro.lnk") "liga ao entrar no Windows"
$r = Invoke-WebRequest "$((Url).Replace('/api', '/inicio'))" -UseBasicParsing -Headers @{ Accept = "text/html" }
Confirmar ($r.Content -match "app-root") "a tela abre"
Invoke-RestMethod "$(Url)/auth/cadastro" -Method Post -ContentType "application/json" -Body ($conta | ConvertTo-Json) | Out-Null
Confirmar (Entra) "conta criada"
$acl = (Get-Acl "$dados\mysql").Access | Where-Object { $_.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value -notin "S-1-5-18", "S-1-5-32-544" }
Confirmar (-not $acl) "pasta do banco só para administradores"

Passo "Atualizar com uma migração nova"
Gerar "900.0.1" $boa
Codigo (Instalar "900.0.1") 0 "atualização terminou bem"
Confirmar (Esperar-Pam "900.0.1") "versão nova no ar"
Confirmar (Entra) "dados continuam"
Confirmar (@(Get-ChildItem "$dados\backups\*antes-de-atualizar*").Count -eq 1) "backup feito antes"
Confirmar (-not (Test-Path "$app\programa.anterior")) "versão antiga apagada"

Passo "Atualizar com uma migração que quebra no meio"
Gerar "900.0.2" $boa, (Migracao "aaaaaaaaaaa2" "aaaaaaaaaaa1" "op.execute('DELETE FROM usuario'); op.execute('CREATE TABLE sobra (id INT)'); op.execute('ISTO NAO E SQL')")
Codigo (Instalar "900.0.2") 20 "o instalador avisa que falhou"
Confirmar (Esperar-Pam "900.0.1") "voltou para a versão anterior"
Confirmar (Entra) "a conta que a migração apagou está de volta"
$resultado = Get-Content "$dados\atualizacoes\resultado.json" -Raw -Encoding utf8 | ConvertFrom-Json
Confirmar (-not $resultado.ok -and $resultado.versao -eq "900.0.2") "a tela vai mostrar o motivo"

Passo "Energia cai no meio da atualização"
& "$app\programa\PAMAgro-Suporte.exe" parar --banco
Rename-Item "$app\programa" "programa.anterior"
New-Item -ItemType Directory "$app\programa" | Out-Null
Copy-Item "$app\programa.anterior\PAMAgro-Suporte.exe" "$app\programa"  # cópia pela metade
Gerar "900.0.3" $boa
Codigo (Instalar "900.0.3") 0 "rodar de novo conserta"
Confirmar ((Esperar-Pam "900.0.3") -and (Entra)) "no ar, com os dados"

Passo "Versão mais antiga sobre dados mais novos"
Gerar "900.0.4" @()
Codigo (Instalar "900.0.4") 20 "recusada"
Confirmar ((Esperar-Pam "900.0.3") -and (Entra)) "continua na versão certa"

Passo "Consertar: serviço apagado, .env e senha do root perdidos"
& "$app\programa\PAMAgro-Suporte.exe" remover-servico
Remove-Item "$dados\.env", "$dados\mysql\root.txt"
& "$app\programa\PAMAgro-Suporte.exe" preparar
Confirmar ($LASTEXITCODE -eq 0) "preparar recria"
Start-Process "$app\programa\PAMAgro.exe" "--segundo-plano"
Confirmar ((Esperar-Pam "900.0.3") -and (Entra)) "no ar, com os dados"

Passo "Desinstalar e instalar de novo"
Confirmar ((Rodar "$app\unins000.exe" "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART") -eq 0) "desinstalou"
foreach ($i in 1..30) { if (-not (Test-Path "$app\programa")) { break }; Start-Sleep 1 }
Confirmar (-not (Get-Service PAMAgroMySQL -ErrorAction SilentlyContinue)) "serviço removido"
Confirmar (-not (Test-Path "$app\programa")) "programa removido"
Confirmar ((Test-Path "$dados\mysql\banco\mysql.ibd") -and (Test-Path "$dados\backups")) "dados e backups ficaram"
Codigo (Instalar "900.0.3") 0 "instalou de novo"
Confirmar ((Esperar-Pam "900.0.3") -and (Entra)) "os dados voltaram"
Write-Host ""
Write-Host "Tudo certo." -ForegroundColor Green
