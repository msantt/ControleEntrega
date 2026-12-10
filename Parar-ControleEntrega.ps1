# Parar-ControleEntrega.ps1 - para backend (8000) e frontend (5173)
# Colocar na RAIZ do repo. Sem console visivel, nao ha janela para fechar:
# e este script que encerra o app.
# NOTA: arquivo em ASCII puro de proposito. O PowerShell 5.1 le .ps1 sem BOM
# como ANSI/Windows-1252, e acentos em UTF-8 quebravam o parser.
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
