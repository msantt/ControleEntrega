# iniciar_oculto.ps1 — alternativa em PowerShell ao ControleEntrega.pyw
# Colocar na RAIZ do repo. Executar com: powershell -WindowStyle Hidden -File .\iniciar_oculto.ps1
# Não usa Start-Process powershell -NoExit (que deixa a janela feia aberta).
$root = $PSScriptRoot
$pyw = Join-Path $root "ControleEntrega.pyw"
$pythonw = Join-Path $root "backend\.venv\Scripts\pythonw.exe"
if (-not (Test-Path $pythonw)) { $pythonw = "pythonw.exe" }
if (-not (Test-Path $pyw)) { Write-Host "ControleEntrega.pyw não encontrado em $root"; exit 1 }
# pythonw.exe não cria console; o .pyw cuida de backend, frontend, logs e navegador.
Start-Process -FilePath $pythonw -ArgumentList "`"$pyw`"" -WindowStyle Hidden
