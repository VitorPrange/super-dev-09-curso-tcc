# Sobe o MySQL da máquina em segundo plano (sem serviço do Windows).
# Uso: .\scripts\mysql-iniciar.ps1   (rode de novo depois de reiniciar o PC)
$base = "C:\Program Files\MySQL\MySQL Server 8.4"
$ini  = "C:\ProgramData\MySQL\MySQL Server 8.4\my.ini"

if (Get-NetTCPConnection -LocalPort 3306 -State Listen -ErrorAction SilentlyContinue) {
    Write-Host "MySQL já está rodando na porta 3306."
    exit 0
}
if (-not (Test-Path "$base\bin\mysqld.exe") -or -not (Test-Path $ini)) {
    # Outra máquina: o MySQL normalmente foi instalado como serviço do Windows.
    $servico = Get-Service -Name "MySQL*" -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($servico) {
        try { Start-Service $servico.Name -ErrorAction Stop; Write-Host "MySQL ($($servico.Name)) iniciado."; exit 0 }
        catch { Write-Host "Não consegui iniciar o serviço $($servico.Name). Abra 'Serviços' do Windows e inicie o MySQL."; exit 1 }
    }
    Write-Host "MySQL não está rodando e não achei como iniciar. Inicie o MySQL 8 e rode de novo."
    exit 1
}
Start-Process -FilePath "$base\bin\mysqld.exe" -ArgumentList "--defaults-file=`"$ini`"" -WindowStyle Hidden
foreach ($i in 1..30) {
    Start-Sleep -Milliseconds 500
    if (Get-NetTCPConnection -LocalPort 3306 -State Listen -ErrorAction SilentlyContinue) {
        Write-Host "MySQL rodando na porta 3306."
        exit 0
    }
}
Write-Host "MySQL não subiu. Veja C:\ProgramData\MySQL\MySQL Server 8.4\mysql-erro.log"
exit 1
