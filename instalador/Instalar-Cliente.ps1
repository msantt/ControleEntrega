# Instalar-Cliente.ps1 - coloca o ControleEntrega num PC que NAO e o servidor.
#
# Nao instala Python, Node nem banco: o sistema roda no servidor e este PC
# so abre a tela. O atalho abre em janela propria (Edge/Chrome --app), com
# icone na Area de Trabalho e no Menu Iniciar - parece um programa instalado.
# (Alternativa: abrir o endereco no Edge/Chrome e clicar em "Instalar app".)
#
# Cada pessoa entra com o PROPRIO login; preferencias e sessoes ficam no
# servidor, entao seguem o usuario em qualquer PC.
#
# Uso: duplo clique em Instalar-Cliente.bat
#   ou: powershell -ExecutionPolicy Bypass -File Instalar-Cliente.ps1 -Servidor http://192.168.0.10:8000
#
# NOTA: ASCII puro de proposito (PowerShell 5.1 le .ps1 sem BOM como ANSI).
param([string]$Servidor)
$ErrorActionPreference = "Stop"

Write-Host "=== ControleEntrega - instalacao no cliente ===" -ForegroundColor Green
if (-not $Servidor) {
    Write-Host "Endereco mostrado no fim do Instalar-Servidor (ex.: http://192.168.0.10:8000)"
    $Servidor = Read-Host "Endereco do servidor"
}
$Servidor = $Servidor.Trim().TrimEnd("/")
if ($Servidor -notmatch "^https?://") { $Servidor = "http://$Servidor" }
if ($Servidor -notmatch ":\d+$" -and $Servidor -notmatch "^https://") { $Servidor = "${Servidor}:8000" }

Write-Host "Testando $Servidor/health ..."
try {
    $h = Invoke-RestMethod -Uri "$Servidor/health" -TimeoutSec 5
    Write-Host "  Servidor respondeu: $($h.status) (versao $($h.version))" -ForegroundColor Green
} catch {
    Write-Host "  Servidor nao respondeu. Confira se ele esta ligado, se foi instalado" -ForegroundColor Yellow
    Write-Host "  com acesso pela rede e se o firewall liberou a porta." -ForegroundColor Yellow
    $r = Read-Host "Criar o atalho mesmo assim? (s/N)"
    if ($r -notmatch "^[sSyY]") { exit 1 }
}

# Navegador que suporta --app (janela sem barra de endereco).
$navs = @(
    "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
    "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe",
    "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
    "$env:LocalAppData\Google\Chrome\Application\chrome.exe"
)
$nav = $navs | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1

# Icone copiado para uma pasta local: o atalho continua bonito mesmo se
# a pasta de onde o instalador rodou (pendrive, rede) sumir.
$pasta = Join-Path $env:LocalAppData "ControleEntrega"
New-Item -ItemType Directory -Force -Path $pasta | Out-Null
$icone = Join-Path $pasta "logo.ico"
$origem = Join-Path (Split-Path -Parent $PSScriptRoot) "logo.ico"
if (Test-Path $origem) { Copy-Item $origem $icone -Force }
Set-Content -Path (Join-Path $pasta "servidor.txt") -Value $Servidor -Encoding Ascii

$shell = New-Object -ComObject WScript.Shell
function Atalho($arquivo) {
    $s = $shell.CreateShortcut($arquivo)
    if ($nav) { $s.TargetPath = $nav; $s.Arguments = "--app=$Servidor/" }
    else { $s.TargetPath = "$Servidor/" }
    $s.Description = "ControleEntrega ($Servidor)"
    if (Test-Path $icone) { $s.IconLocation = $icone }
    $s.Save(); Write-Host "  $arquivo"
}
$menu = Join-Path ([Environment]::GetFolderPath("Programs")) "ControleEntrega"
New-Item -ItemType Directory -Force -Path $menu | Out-Null
Atalho (Join-Path ([Environment]::GetFolderPath("Desktop")) "ControleEntrega.lnk")
Atalho (Join-Path $menu "ControleEntrega.lnk")

Write-Host ""
Write-Host "Pronto! Abra pelo atalho 'ControleEntrega'." -ForegroundColor Green
Write-Host "Dica: na tela 'Meu perfil > Este computador' de um nome a este PC"
Write-Host "(ex.: Balcao 2) para reconhece-lo na lista de sessoes."
Read-Host "Pressione Enter para fechar"
