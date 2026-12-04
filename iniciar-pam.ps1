# Sobe o PAM Agro inteiro: MySQL, back-end (porta 8000) e front-end (porta 4200).
# Uso, na pasta do projeto:   .\iniciar-pam.ps1
# Cada servidor abre na sua própria janela do PowerShell; feche a janela para desligar aquele servidor.
$raiz = $PSScriptRoot

if (-not (Test-Path "$raiz\back-end\.venv\Scripts\python.exe") -or -not (Test-Path "$raiz\front-end\node_modules")) {
    Write-Host "Falta instalar. Rode primeiro: .\instalar-pam.ps1" -ForegroundColor Yellow
    exit 1
}

# 1. MySQL (não é serviço do Windows nesta máquina: precisa subir depois de ligar o PC)
& "$raiz\back-end\scripts\mysql-iniciar.ps1"
if ($LASTEXITCODE -ne 0) { exit 1 }

function Test-Porta($porta) { [bool](Get-NetTCPConnection -LocalPort $porta -State Listen -ErrorAction SilentlyContinue) }

# 2. Back-end: aplica migrações pendentes e sobe a API (recarrega sozinho ao salvar um .py)
if (Test-Porta 8000) {
    Write-Host "Back-end já está rodando na porta 8000."
} else {
    Start-Process powershell -WorkingDirectory "$raiz\back-end" -ArgumentList "-NoExit", "-Command",
        "`$host.UI.RawUI.WindowTitle = 'PAM Agro - back-end'; .\.venv\Scripts\python -m alembic upgrade head; .\.venv\Scripts\python -m fastapi dev app/main.py"
}

# 3. Front-end
if (Test-Porta 4200) {
    Write-Host "Front-end já está rodando na porta 4200."
} else {
    Start-Process powershell -WorkingDirectory "$raiz\front-end" -ArgumentList "-NoExit", "-Command",
        "`$host.UI.RawUI.WindowTitle = 'PAM Agro - front-end'; npm start"
}

# 4. Espera a API responder e abre o navegador
foreach ($i in 1..60) {
    try { Invoke-RestMethod http://127.0.0.1:8000/api/health -TimeoutSec 2 | Out-Null; break } catch { Start-Sleep -Seconds 1 }
}
Write-Host "PAM Agro: http://localhost:4200  (API: http://localhost:8000/docs)"
Start-Process "http://localhost:4200"
