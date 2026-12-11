# Volta os dados ao cenário de demonstração (notas, vendas, financeiro e histórico de exemplo).
# As contas de usuário ficam. Uso, na pasta do projeto:   .\resetar-demo.ps1
$raiz = $PSScriptRoot
& "$raiz\back-end\scripts\mysql-iniciar.ps1"
if ($LASTEXITCODE -ne 0) { exit 1 }
Push-Location "$raiz\back-end"
$env:PYTHONIOENCODING = "utf-8"
.\.venv\Scripts\python -m alembic upgrade head
.\.venv\Scripts\python -m scripts.resetar_demo
$codigo = $LASTEXITCODE
Pop-Location
exit $codigo
