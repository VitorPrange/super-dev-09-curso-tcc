@echo off
rem Duplo clique: sobe o Pet Agro (MySQL, back-end e front-end) e abre o navegador.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0iniciar-pam.ps1"
if errorlevel 1 pause
