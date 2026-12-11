# iniciar_oculto.ps1 - alternativa em PowerShell ao ControleEntrega.pyw
# Colocar na RAIZ do repo. Executar com: powershell -WindowStyle Hidden -File .\iniciar_oculto.ps1
# Nao usa Start-Process powershell -NoExit (que deixa a janela feia aberta).
# NOTA: arquivo em ASCII puro de proposito. O PowerShell 5.1 le .ps1 sem BOM
# como ANSI/Windows-1252, e acentos em UTF-8 quebravam o parser.
$root = $PSScriptRoot
$pyw = Join-Path $root "ControleEntrega.pyw"
$pythonw = Join-Path $root "backend\.venv\Scripts\pythonw.exe"
if (-not (Test-Path $pythonw)) { $pythonw = "pythonw.exe" }
if (-not (Test-Path $pyw)) { Write-Host "ControleEntrega.pyw nao encontrado em $root"; exit 1 }
# pythonw.exe nao cria console; o .pyw cuida de migrations, servidor, logs e navegador.
Start-Process -FilePath $pythonw -ArgumentList "`"$pyw`"" -WindowStyle Hidden
