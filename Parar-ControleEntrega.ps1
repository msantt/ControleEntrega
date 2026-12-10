# Parar-ControleEntrega.ps1 — para backend (8000) e frontend (5173)
# Colocar na RAIZ do repo. Sem console visível, não há janela para fechar:
# é este script que encerra o app.
function Stop-PortProcess {
    param([int]$Port)
    $conns = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    foreach ($c in $conns) {
        Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue
        Write-Host "Encerrado processo na porta $Port (PID $($c.OwningProcess))"
    }
}
Stop-PortProcess -Port 8000
Stop-PortProcess -Port 5173
Write-Host "ControleEntrega parado."
