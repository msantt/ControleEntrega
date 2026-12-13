# Parar-ControleEntrega.ps1 - encerra o servidor do ControleEntrega.
# Sem console visivel nao ha janela para fechar: e este script que encerra.
# Le a porta do backend\.env (PORT, padrao 8000). A 5173 e o Vite de
# desenvolvimento (npm run dev), encerrado tambem por conveniencia.
#
# Com WORKERS > 1 o uvicorn e um processo "pai" com varios "filhos".
# Matar so o pai deixaria os filhos orfaos atendendo na porta, por isso
# o script derruba a ARVORE inteira (filhos primeiro, depois o pai).
# NOTA: ASCII puro de proposito (PowerShell 5.1 le .ps1 sem BOM como ANSI).
$porta = 8000
$envArq = Join-Path $PSScriptRoot "backend\.env"
if (Test-Path $envArq) {
    foreach ($l in Get-Content $envArq) { if ($l -match "^\s*PORT\s*=\s*(\d+)") { $porta = [int]$Matches[1] } }
}

function Stop-Tree {
    param([int]$ProcId)
    $filhos = Get-CimInstance Win32_Process -Filter "ParentProcessId = $ProcId" -ErrorAction SilentlyContinue
    foreach ($f in $filhos) { Stop-Tree -ProcId $f.ProcessId }
    Stop-Process -Id $ProcId -Force -ErrorAction SilentlyContinue
}

function Stop-PortProcess {
    param([int]$Port)
    $conns = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    foreach ($c in ($conns | Select-Object -ExpandProperty OwningProcess -Unique)) {
        # Sobe ate o processo uvicorn mais alto (o "pai"), para levar todos os filhos junto.
        $alvo = $c
        $proc = Get-CimInstance Win32_Process -Filter "ProcessId = $c" -ErrorAction SilentlyContinue
        while ($proc -and $proc.ParentProcessId) {
            $pai = Get-CimInstance Win32_Process -Filter "ProcessId = $($proc.ParentProcessId)" -ErrorAction SilentlyContinue
            if (-not $pai -or $pai.Name -notmatch "^pythonw?\.exe$") { break }
            $alvo = $pai.ProcessId; $proc = $pai
        }
        Stop-Tree -ProcId $alvo
        Write-Host "Encerrado servidor na porta $Port (PID $alvo e filhos)"
    }
}
Stop-PortProcess -Port $porta
Stop-PortProcess -Port 5173
Write-Host "ControleEntrega parado."
