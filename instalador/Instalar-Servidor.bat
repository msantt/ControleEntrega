@echo off
rem Duplo clique: roda o instalador do servidor sem precisar mexer na ExecutionPolicy.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Instalar-Servidor.ps1" %*
