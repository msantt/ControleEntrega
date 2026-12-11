# Instalar-Servidor.ps1 - instala (ou ATUALIZA) o ControleEntrega neste PC.
#
# O "servidor" e o PC que roda o backend + banco. Os outros PCs so abrem
# o sistema no navegador (use Instalar-Cliente.bat neles).
#
# Pode rodar quantas vezes quiser: rodar de novo = atualizar
# (reinstala dependencias, aplica migrations, recompila a tela).
#
# Pre-requisitos (instale antes):
#   - Python 3.11+  (marcar "Add python.exe to PATH")  https://www.python.org
#   - Node.js 20 LTS                                    https://nodejs.org
#   - PostgreSQL 16 (anote a senha do usuario postgres) https://www.postgresql.org
#     ...ou Docker Desktop e rode: docker compose up -d db
#
# Uso:  duplo clique em Instalar-Servidor.bat
#   ou: powershell -ExecutionPolicy Bypass -File Instalar-Servidor.ps1 [-Rede] [-Demo] [-IniciarComWindows]
#     -Rede              outros PCs da rede podem acessar (abre a porta no firewall)
#     -Demo              cria dados de exemplo (pedidos, clientes...) para testar
#     -IniciarComWindows sobe o sistema sozinho quando o Windows liga
#
# NOTA: ASCII puro de proposito (PowerShell 5.1 le .ps1 sem BOM como ANSI).
param(
    [switch]$Rede,
    [switch]$Demo,
    [switch]$IniciarComWindows
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "backend"
$Frontend = Join-Path $Root "frontend"
$Venv = Join-Path $Backend ".venv"
$Py = Join-Path $Venv "Scripts\python.exe"
$Pyw = Join-Path $Venv "Scripts\pythonw.exe"

function Etapa($n, $msg) { Write-Host ""; Write-Host "[$n] $msg" -ForegroundColor Cyan }
function Falha($msg) {
    Write-Host ""; Write-Host "ERRO: $msg" -ForegroundColor Red
    Read-Host "Pressione Enter para sair"; exit 1
}
function Rodar($exe, [string[]]$argumentos, $pasta) {
    Push-Location $pasta
    try { & $exe @argumentos; if ($LASTEXITCODE -ne 0) { throw "codigo $LASTEXITCODE" } }
    finally { Pop-Location }
}

Write-Host "=== ControleEntrega - instalacao do servidor ===" -ForegroundColor Green
Write-Host "Pasta: $Root"

# Perguntas que viram parametros (quem clicou no .bat nao passou nada).
if (-not $PSBoundParameters.ContainsKey("Rede")) {
    $r = Read-Host "Outros computadores da rede vao usar o sistema? (s/N)"
    $Rede = $r -match "^[sSyY]"
}
if (-not $PSBoundParameters.ContainsKey("Demo") -and -not (Test-Path (Join-Path $Backend ".env"))) {
    $r = Read-Host "Criar dados de demonstracao para testar? (s/N)"
    $Demo = $r -match "^[sSyY]"
}

Etapa 1 "Conferindo pre-requisitos"
$python = Get-Command py -ErrorAction SilentlyContinue
if ($python) { $pyLauncher = @("py", "-3") } else {
    $python = Get-Command python -ErrorAction SilentlyContinue
    if (-not $python) { Falha "Python nao encontrado. Instale o Python 3.11+ marcando 'Add python.exe to PATH'." }
    $pyLauncher = @("python")
}
$node = Get-Command npm -ErrorAction SilentlyContinue
if (-not $node) { Falha "Node.js (npm) nao encontrado. Instale o Node.js 20 LTS." }
Write-Host "  Python e Node OK."

Etapa 2 "Ambiente Python (backend\.venv)"
if (-not (Test-Path $Py)) {
    $exe = $pyLauncher[0]; $resto = @($pyLauncher | Select-Object -Skip 1) + @("-m", "venv", $Venv)
    Rodar $exe $resto $Backend
}
Rodar $Py @("-m", "pip", "install", "--upgrade", "pip", "-q") $Backend
Rodar $Py @("-m", "pip", "install", "-r", "requirements.txt", "-q") $Backend
Write-Host "  Dependencias instaladas."

Etapa 3 "Configuracao (backend\.env)"
$cfg = @("-m", "app.scripts.configurar")
if ($Rede) { $cfg += "--rede" }
Rodar $Py $cfg $Backend

Etapa 4 "Banco de dados (migrations + dados iniciais)"
try { Rodar $Py @("-m", "alembic", "upgrade", "head") $Backend }
catch { Falha "Nao consegui acessar o banco. O PostgreSQL esta ligado? Usuario/senha/banco do backend\.env existem?" }
$seed = @("-m", "app.scripts.seed"); if ($Demo) { $seed += "--demo" }
Rodar $Py $seed $Backend

Etapa 5 "Compilando a tela (frontend\dist)"
Rodar "npm" @("ci", "--no-audit", "--no-fund") $Frontend
Rodar "npm" @("run", "build") $Frontend

Etapa 6 "Atalhos"
$icone = Join-Path $Root "logo.ico"
$pyw = Join-Path $Root "ControleEntrega.pyw"
$shell = New-Object -ComObject WScript.Shell
function Atalho($arquivo, $alvo, $argumentos, $descricao) {
    $s = $shell.CreateShortcut($arquivo)
    $s.TargetPath = $alvo; $s.Arguments = $argumentos; $s.WorkingDirectory = $Root
    $s.Description = $descricao
    if (Test-Path $icone) { $s.IconLocation = $icone }
    $s.Save(); Write-Host "  $arquivo"
}
$menu = Join-Path ([Environment]::GetFolderPath("Programs")) "ControleEntrega"
New-Item -ItemType Directory -Force -Path $menu | Out-Null
$desk = [Environment]::GetFolderPath("Desktop")
Atalho (Join-Path $desk "ControleEntrega.lnk") $Pyw "`"$pyw`"" "ControleEntrega - expedicao com rastreio por palete"
Atalho (Join-Path $menu "ControleEntrega.lnk") $Pyw "`"$pyw`"" "ControleEntrega - expedicao com rastreio por palete"
Atalho (Join-Path $menu "Parar ControleEntrega.lnk") "powershell.exe" "-ExecutionPolicy Bypass -WindowStyle Hidden -File `"$(Join-Path $Root 'Parar-ControleEntrega.ps1')`"" "Encerra o servidor do ControleEntrega"
if ($IniciarComWindows) {
    Atalho (Join-Path ([Environment]::GetFolderPath("Startup")) "ControleEntrega.lnk") $Pyw "`"$pyw`"" "ControleEntrega (inicia com o Windows)"
}

$porta = "8000"
$envTxt = Get-Content (Join-Path $Backend ".env") -ErrorAction SilentlyContinue
foreach ($l in $envTxt) { if ($l -match "^\s*PORT\s*=\s*(\d+)") { $porta = $Matches[1] } }

if ($Rede) {
    Etapa 7 "Firewall (porta $porta)"
    try {
        $regra = Get-NetFirewallRule -DisplayName "ControleEntrega" -ErrorAction SilentlyContinue
        if ($regra) { Remove-NetFirewallRule -DisplayName "ControleEntrega" }
        New-NetFirewallRule -DisplayName "ControleEntrega" -Direction Inbound -Protocol TCP -LocalPort $porta -Action Allow -Profile Private,Domain | Out-Null
        Write-Host "  Porta $porta liberada (redes privadas/dominio)."
    } catch {
        Write-Host "  Sem permissao para o firewall. Rode este instalador como Administrador," -ForegroundColor Yellow
        Write-Host "  ou libere a porta $porta manualmente." -ForegroundColor Yellow
    }
}

Write-Host ""
Write-Host "=== Pronto! ===" -ForegroundColor Green
Write-Host "Abra pelo atalho 'ControleEntrega' na Area de Trabalho."
Write-Host "Neste PC:  http://localhost:$porta"
if ($Rede) {
    $ips = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" }
    foreach ($ip in $ips) { Write-Host "Outros PCs: http://$($ip.IPAddress):$porta  (use no Instalar-Cliente)" }
}
Write-Host "Login inicial: o ADMIN_EMAIL / ADMIN_PASSWORD do backend\.env (troque a senha no 1o acesso)."
Read-Host "Pressione Enter para fechar"
