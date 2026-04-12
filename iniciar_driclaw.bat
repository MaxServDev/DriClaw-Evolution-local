@echo off
setlocal
title Servidor DriClaw
echo ===================================================
powershell -NoProfile -Command "Write-Host ('Iniciando o C' + [char]233 + 'rebro da DriClaw...')"
echo Por favor, nao feche esta janela se quiser mante-la online.
echo ===================================================
cd /d "C:\projetos\DriClaw-EvoLocal"
set PYTHONUTF8=1
".venv\Scripts\python.exe" main.py
