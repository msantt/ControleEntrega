# Criar-Atalho-Desktop.ps1 — cria o atalho "ControleEntrega" na Área de Trabalho
# Colocar na RAIZ do repo e executar 1 vez (botão direito -> Executar com PowerShell).
# O atalho aponta para ControleEntrega.pyw com pythonw.exe: duplo clique, sem console.
$root = $PSScriptRoot
$pyw = Join-Path $root "ControleEntrega.pyw"
$pythonw = Join-Path $root "backend\.venv\Scripts\pythonw.exe"
if (-not (Test-Path $pythonw)) { $pythonw = "pythonw.exe" }
$desktop = [Environment]::GetFolderPath("Desktop")
$lnk = Join-Path $desktop "ControleEntrega.lnk"
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($lnk)
$shortcut.TargetPath = $pythonw
$shortcut.Arguments = "`"$pyw`""
$shortcut.WorkingDirectory = $root
$shortcut.Description = "ControleEntrega — Expedição com rastreio por palete"
$icon = Join-Path $root "logo.ico"
if (Test-Path $icon) { $shortcut.IconLocation = $icon }
$shortcut.Save()
Write-Host "Atalho criado em $lnk"
