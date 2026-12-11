# Parar-ControleEntrega.ps1 - encerra o servidor do ControleEntrega.
# Sem console visivel nao ha janela para fechar: e este script que encerra.
# Le a porta do backend\.env (PORT, padrao 8000). A 5173 e o Vite de
# desenvolvimento (npm run dev), encerrado tambem por conveniencia.
# NOTA: ASCII puro de proposito (PowerShell 5.1 le .ps1 sem BOM como ANSI).
$porta = 8000
$env = Join-Path $PSScriptRoot "backend\.env"
if (Test-Path $env) {
    foreach ($l in Get-Content $env) { if ($l -match "^\s*PORT\s*=\s*(\d+)") { $porta = [int]$Matches[1] } }
}
function Stop-PortProcess {
    param([int]$Port)
    $conns = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    foreach ($c in $conns) {
        Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue
        Write-Host "Encerrado processo na porta $Port (PID $($c.OwningProcess))"
    }
}
Stop-PortProcess -Port $porta
Stop-PortProcess -Port 5173
Write-Host "ControleEntrega parado."
