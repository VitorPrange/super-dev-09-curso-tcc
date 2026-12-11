@echo off
rem Duplo clique: volta os dados ao cenario de demonstracao (as contas ficam).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0resetar-demo.ps1"
pause
