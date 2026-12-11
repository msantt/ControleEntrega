@echo off
rem Duplo clique: cria o atalho do ControleEntrega apontando para o servidor.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Instalar-Cliente.ps1" %*
