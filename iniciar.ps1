$pgServiceName = "postgresql-x64-18"
$pgCtl = "C:\Program Files\PostgreSQL\18\bin\pg_ctl.exe"
$pgData = "C:\Program Files\PostgreSQL\18\data"
$root = "C:\Users\dejes\Downloads\Github\ControleEntrega"

$backendDir = "$root\backend"
$frontendDir = "$root\frontend"
$venvActivate = if (Test-Path "$root\.venv\Scripts\Activate.ps1") {
    "$root\.venv\Scripts\Activate.ps1"
} else {
    "$backendDir\.venv\Scripts\Activate.ps1"
}

$backendPort = 8000
$frontendPort = 5173

function Stop-PortProcess {
    param([int]$Port)
    $conns = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if ($conns) {
        $pids = $conns | Select-Object -ExpandProperty OwningProcess -Unique
        foreach ($procId in $pids) {
            if ($procId -and $procId -ne $PID) {
                Write-Host "Encerrando processo PID $procId na porta $Port..." -ForegroundColor DarkYellow
                Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
            }
        }
        Start-Sleep -Milliseconds 600
    }
}

# 1. PostgreSQL 18
$pgPortOpen = Get-NetTCPConnection -LocalPort 5432 -State Listen -ErrorAction SilentlyContinue
$pgService = Get-Service -Name "*postgresql*18*" -ErrorAction SilentlyContinue | Select-Object -First 1

if ($pgPortOpen) {
    Write-Host "PostgreSQL 18 ja esta rodando (porta 5432 ativa)." -ForegroundColor Green
} elseif ($pgService) {
    Write-Host "Iniciando servico $($pgService.Name)..." -ForegroundColor Yellow
    Start-Service -Name $pgService.Name
} elseif (Test-Path $pgCtl) {
    Write-Host "Iniciando PostgreSQL 18 via pg_ctl..." -ForegroundColor Yellow
    & $pgCtl start -D $pgData
}

# 2. Backend (FastAPI -> app:app na porta 8000)
Stop-PortProcess -Port $backendPort
Write-Host "Iniciando Backend (FastAPI)..." -ForegroundColor Yellow
$backendCmd = "Set-Location '$backendDir'; if (Test-Path '$venvActivate') { Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force; & '$venvActivate' }; uvicorn app:app --reload --host 0.0.0.0 --port $backendPort"
Start-Process powershell -ArgumentList "-NoExit", "-Command", $backendCmd

# 3. Frontend (Vite na porta 5173)
Stop-PortProcess -Port $frontendPort
Write-Host "Iniciando Frontend (Vite)..." -ForegroundColor Yellow
$frontendCmd = "Set-Location '$frontendDir'; npm run dev -- --port $frontendPort"
Start-Process powershell -ArgumentList "-NoExit", "-Command", $frontendCmd

Start-Sleep -Seconds 2
Start-Process "http://localhost:$frontendPort"

Write-Host "Servidores iniciados!" -ForegroundColor Cyan
Write-Host "  Backend:  http://localhost:$backendPort" -ForegroundColor Cyan
Write-Host "  Frontend: http://localhost:$frontendPort" -ForegroundColor Cyan