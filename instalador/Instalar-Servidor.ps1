# Instalar-Servidor.ps1 - instala (ou ATUALIZA) o ControleEntrega neste PC, em 1 clique.
#
# O "servidor" e o PC que roda o backend + banco. Os outros PCs so abrem
# o sistema no navegador (use Instalar-Cliente.bat neles).
#
# O que ele faz sozinho (e pula o que ja estiver pronto):
#   0. pede permissao de administrador (instalar programas e liberar o firewall exigem)
#   1. instala o que faltar pelo winget (ja vem no Windows 10/11):
#        Python 3.12, PostgreSQL 16 e - so se a tela nao vier compilada no ZIP - Node.js
#   2. cria o ambiente Python (backend\.venv) e instala as dependencias
#   3. cria o usuario e o banco no PostgreSQL com senha aleatoria (sem SQL na mao)
#   4. gera o backend\.env, aplica as migrations, cria o admin
#   5. atalhos, firewall, e LIGA o servidor uma vez para conferir que responde
#
# Pode rodar quantas vezes quiser: rodar de novo = atualizar (para o servidor,
# reinstala dependencias, aplica migrations, recompila a tela se mudou).
#
# Uso:  duplo clique em Instalar-Servidor.bat
#   ou: powershell -ExecutionPolicy Bypass -File Instalar-Servidor.ps1 [-Rede] [-Demo] [-IniciarComWindows] [-CompilarTela]
#     -Rede              outros PCs da rede podem acessar (abre a porta no firewall)
#     -Demo              cria dados de exemplo (pedidos, clientes...) para testar
#     -IniciarComWindows sobe o sistema sozinho quando o Windows liga
#     -CompilarTela      recompila a tela mesmo que a versao nao tenha mudado (quem mexeu no frontend)
#     -SemPerguntas      nao pergunta nada (usa os padroes): para preparar maquinas em serie e para o CI.
#                        Se ja houver PostgreSQL, a senha do 'postgres' vem da variavel CE_PG_ADMIN_SENHA.
#
# NOTA: ASCII puro de proposito (PowerShell 5.1 le .ps1 sem BOM como ANSI).
param(
    [switch]$Rede,
    [switch]$Demo,
    [switch]$IniciarComWindows,
    [switch]$CompilarTela,
    [switch]$SemPerguntas
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "backend"
$Frontend = Join-Path $Root "frontend"
$Venv = Join-Path $Backend ".venv"
$Py = Join-Path $Venv "Scripts\python.exe"
$Pyw = Join-Path $Venv "Scripts\pythonw.exe"
$ArqEnv = Join-Path $Backend ".env"

function Etapa($n, $msg) { Write-Host ""; Write-Host "[$n] $msg" -ForegroundColor Cyan }
function Falha($msg) {
    Write-Host ""; Write-Host "ERRO: $msg" -ForegroundColor Red
    if (-not $SemPerguntas) { Read-Host "Pressione Enter para sair" }
    exit 1
}
function Rodar($exe, [string[]]$argumentos, $pasta) {
    Push-Location $pasta
    try { & $exe @argumentos; if ($LASTEXITCODE -ne 0) { throw "codigo $LASTEXITCODE" } }
    finally { Pop-Location }
}
function Perguntar($texto, [bool]$padrao) {
    if ($SemPerguntas) { return $padrao }
    $dica = if ($padrao) { "(S/n)" } else { "(s/N)" }
    $r = Read-Host "$texto $dica"
    if ([string]::IsNullOrWhiteSpace($r)) { return $padrao }
    return $r -match "^[sSyY]"
}

# ---------------------------------------------------------------------------
# 0. Administrador
# ---------------------------------------------------------------------------
# Instalar Python/PostgreSQL para todos os usuarios e mexer no firewall exige
# admin. Em vez de pedir "clique com o direito > Executar como administrador",
# o proprio script se reabre elevado (aparece a janela do UAC) com os mesmos parametros.
$ehAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $ehAdmin) {
    $argumentos = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "`"$PSCommandPath`"")
    foreach ($k in $PSBoundParameters.Keys) { $argumentos += "-$k" }
    try { Start-Process powershell.exe -Verb RunAs -ArgumentList $argumentos }
    catch { Falha "Preciso de permissao de administrador para instalar. Clique em 'Sim' na janela do Windows." }
    exit 0
}

Write-Host "=== ControleEntrega - instalacao do servidor ===" -ForegroundColor Green
Write-Host "Pasta: $Root"

# ZIP baixado da internet vem "marcado" pelo Windows (Mark of the Web) e alguns
# scripts podem ser bloqueados. Desmarca tudo da pasta do projeto.
Get-ChildItem $Root -Recurse -File -ErrorAction SilentlyContinue | Unblock-File -ErrorAction SilentlyContinue

# Atualizacao: se o servidor esta rodando, para antes (senao continuaria com o codigo velho
# e seguraria arquivos que o pip precisa trocar).
$parar = Join-Path $Root "Parar-ControleEntrega.ps1"
if (Test-Path $parar) { & $parar | Out-Null }

# Perguntas que viram parametros (quem clicou no .bat nao passou nada).
if (-not $PSBoundParameters.ContainsKey("Rede")) {
    $Rede = Perguntar "Outros computadores da rede vao usar o sistema?" $false
}
if (-not $PSBoundParameters.ContainsKey("Demo") -and -not (Test-Path $ArqEnv)) {
    $Demo = Perguntar "Criar dados de demonstracao para testar?" $false
}
if ($Rede -and -not $PSBoundParameters.ContainsKey("IniciarComWindows")) {
    $IniciarComWindows = Perguntar "Ligar o sistema sozinho quando este PC iniciar? (recomendado no servidor)" $true
}

# ---------------------------------------------------------------------------
# 1. Programas necessarios
# ---------------------------------------------------------------------------
function Atualizar-Path {
    # Programa recem-instalado mexe no PATH do registro, mas esta janela ainda tem o antigo.
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
}
function Instalar-Winget($id, $nome, $override) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        Falha "Falta o $nome e este Windows nao tem o winget (Instalador de Aplicativo da Microsoft Store). Instale o $nome manualmente e rode este instalador de novo."
    }
    Write-Host "  Instalando $nome pelo winget (pode levar alguns minutos)..."
    $a = @("install", "--id", $id, "-e", "--silent", "--accept-package-agreements", "--accept-source-agreements",
           "--disable-interactivity")
    if ($override) { $a += @("--override", $override) }
    & winget @a
    # 0x8A15002B / 0x8A150061 = "ja instalado / nada para atualizar": tudo bem
    if ($LASTEXITCODE -ne 0 -and $LASTEXITCODE -ne -1978335189 -and $LASTEXITCODE -ne -1978335135) {
        Falha "O winget nao conseguiu instalar o $nome (codigo $LASTEXITCODE). Instale manualmente e rode de novo."
    }
    Atualizar-Path
}
function Achar-Python {
    # Devolve o comando para chamar um Python suportado (3.11 a 3.13), ou $null.
    # Preferimos o 3.12 (o que o CI testa). Versao mais nova NAO serve so por ser nova:
    # as bibliotecas binarias (bcrypt, psycopg...) e o modo de varios processos ainda
    # nao foram testados nela - foi exatamente o que quebrou com o 3.15.
    # "Continue" aqui dentro: no PowerShell 5.1, com "Stop", o 2>$null de um programa
    # que escreve no stderr vira excecao e derrubaria o instalador.
    $ErrorActionPreference = "Continue"
    foreach ($cand in @(@("py", "-3.12"), @("py", "-3.13"), @("py", "-3.11"), @("python"))) {
        $cmd = Get-Command $cand[0] -ErrorAction SilentlyContinue
        if (-not $cmd) { continue }
        # Armadilha classica: "python" na pasta WindowsApps e um atalho que so abre a
        # Microsoft Store. Existe, mas nao e Python. Ignora.
        if ($cmd.Source -like "*\WindowsApps\*") { continue }
        $resto = @($cand | Select-Object -Skip 1)
        $v = & $cand[0] @resto -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
        if ($LASTEXITCODE -ne 0 -or -not $v) { continue }
        $ver = [version]"$v"
        if ($ver -ge [version]"3.11" -and $ver -lt [version]"3.14") { return , $cand }
    }
    return $null
}
function Nova-Senha {
    # 24 caracteres aleatorios de verdade (gerador criptografico), so letras e numeros.
    $b = New-Object byte[] 18
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
    return ([Convert]::ToBase64String($b) -replace "[+/=]", "x")
}

Etapa 1 "Programas necessarios"
$pyLauncher = Achar-Python
if (-not $pyLauncher) {
    Instalar-Winget "Python.Python.3.12" "Python 3.12" "/quiet InstallAllUsers=1 PrependPath=1 Include_launcher=1 Include_test=0"
    $pyLauncher = Achar-Python
    if (-not $pyLauncher) { Falha "Instalei o Python, mas esta janela ainda nao o enxerga. Feche e rode o instalador de novo." }
}
Write-Host "  Python OK ($($pyLauncher -join ' '))."

# A tela compilada (frontend\dist) ja vem no ZIP do Release. So precisa do Node
# se ela nao veio, se e de outra versao, ou se voce pediu -CompilarTela.
$versaoApp = (Get-Content (Join-Path $Frontend "package.json") -Raw | ConvertFrom-Json).version
$marca = Join-Path $Frontend "dist\.versao"
$telaPronta = (Test-Path (Join-Path $Frontend "dist\index.html")) -and (Test-Path $marca) -and ((Get-Content $marca -Raw).Trim() -eq $versaoApp)
$precisaCompilar = $CompilarTela -or -not $telaPronta
if ($precisaCompilar -and -not (Get-Command npm -ErrorAction SilentlyContinue)) {
    Instalar-Winget "OpenJS.NodeJS.LTS" "Node.js LTS" $null
    if (-not (Get-Command npm -ErrorAction SilentlyContinue)) { Falha "Instalei o Node.js, mas esta janela ainda nao o enxerga. Feche e rode o instalador de novo." }
}
if ($precisaCompilar) { Write-Host "  Node.js OK (a tela sera compilada)." } else { Write-Host "  Tela $versaoApp ja compilada: Node.js nao e necessario." }

# PostgreSQL: usa o que ja existe (servico do Windows ou algo na porta 5432, ex. Docker);
# se nao houver nenhum, instala com uma senha de superusuario aleatoria.
$senhaAdmin = $null
$svc = Get-Service -Name "postgresql*" -ErrorAction SilentlyContinue | Select-Object -First 1
$escuta5432 = Get-NetTCPConnection -LocalPort 5432 -State Listen -ErrorAction SilentlyContinue
if (-not $svc -and -not $escuta5432) {
    $senhaAdmin = Nova-Senha
    Instalar-Winget "PostgreSQL.PostgreSQL.16" "PostgreSQL 16" `
        "--mode unattended --unattendedmodeui none --superpassword `"$senhaAdmin`" --serverport 5432 --disable-components pgAdmin,stackbuilder"
    # Guarda a senha do superusuario num arquivo que so administradores leem.
    # O sistema NAO usa essa senha (usa o usuario 'controle'); ela serve para manutencao/backup.
    $arqSenha = Join-Path $Backend "SENHA-POSTGRES.txt"
    "Senha do usuario 'postgres' (superusuario do PostgreSQL), gerada em $(Get-Date -Format 'dd/MM/yyyy HH:mm'):`r`n$senhaAdmin`r`n`r`nGuarde num cofre de senhas e apague este arquivo." |
        Set-Content -Path $arqSenha -Encoding ASCII
    icacls $arqSenha /inheritance:r /grant:r "*S-1-5-32-544:F" | Out-Null
    $svc = Get-Service -Name "postgresql*" -ErrorAction SilentlyContinue | Select-Object -First 1
}
if ($svc -and $svc.Status -ne "Running") {
    Write-Host "  Ligando o servico $($svc.Name)..."
    # Primeiro "Automatico": servico DESATIVADO nao liga com Start-Service (e precisa voltar sozinho no boot).
    Set-Service $svc.Name -StartupType Automatic
    Start-Service $svc.Name
}
Write-Host "  PostgreSQL OK."

# ---------------------------------------------------------------------------
# 2. Ambiente Python
# ---------------------------------------------------------------------------
Etapa 2 "Ambiente Python (backend\.venv)"
if (Test-Path $Py) {
    # Ambiente de uma instalacao antiga feito com Python fora da faixa suportada: refaz.
    $ErrorActionPreference = "Continue"
    $vv = & $Py -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
    $ErrorActionPreference = "Stop"
    if (-not $vv -or [version]"$vv" -lt [version]"3.11" -or [version]"$vv" -ge [version]"3.14") {
        Write-Host "  O ambiente existente usa Python $vv (fora de 3.11-3.13). Recriando..."
        Remove-Item -Recurse -Force $Venv
    }
}
if (-not (Test-Path $Py)) {
    $exe = $pyLauncher[0]; $resto = @($pyLauncher | Select-Object -Skip 1) + @("-m", "venv", $Venv)
    Rodar $exe $resto $Backend
}
Rodar $Py @("-m", "pip", "install", "--upgrade", "pip", "-q", "--disable-pip-version-check") $Backend
Rodar $Py @("-m", "pip", "install", "-r", "requirements.txt", "-q", "--disable-pip-version-check") $Backend
Write-Host "  Dependencias instaladas."

# ---------------------------------------------------------------------------
# 3. Banco de dados (cria usuario + banco sozinho)
# ---------------------------------------------------------------------------
Etapa 3 "Banco de dados"
# A senha do superusuario vai por variavel de ambiente (nao aparece na lista de processos)
# e e apagada logo depois. Codigos: 0 pronto, 2 precisa senha, 3 senha errada, 4 inacessivel.
if ($senhaAdmin) { $env:CE_PG_ADMIN_SENHA = $senhaAdmin }
try {
    for ($tentativa = 1; ; $tentativa++) {
        Push-Location $Backend
        try { & $Py -m app.scripts.preparar_banco; $cod = $LASTEXITCODE } finally { Pop-Location }
        if ($cod -eq 0) { break }
        if ($cod -eq 4) { Falha "O PostgreSQL nao responde em localhost:5432. Confira se o servico 'postgresql' esta ligado (services.msc)." }
        if ($cod -ne 2 -and $cod -ne 3) { Falha "Falha inesperada ao preparar o banco (codigo $cod)." }
        if ($cod -eq 3) { Write-Host "  Senha incorreta." -ForegroundColor Yellow }
        if ($SemPerguntas) { Falha "Ja existe um PostgreSQL e a senha do 'postgres' (CE_PG_ADMIN_SENHA) nao veio ou esta errada." }
        if ($tentativa -gt 3) { Falha "Senha do 'postgres' incorreta 3 vezes. Se esqueceu, veja INSTALACAO.md (Problemas comuns)." }
        Write-Host "  Ja existe um PostgreSQL neste PC. Preciso da senha do usuario 'postgres' UMA vez,"
        Write-Host "  so para criar o banco do sistema ou acertar o dono das tabelas (ela nao e gravada)."
        $seg = Read-Host "  Senha do usuario 'postgres'" -AsSecureString
        $env:CE_PG_ADMIN_SENHA = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($seg))
    }
} finally { Remove-Item Env:CE_PG_ADMIN_SENHA -ErrorAction SilentlyContinue }

# ---------------------------------------------------------------------------
# 4. Configuracao + migrations + dados iniciais
# ---------------------------------------------------------------------------
Etapa 4 "Configuracao (backend\.env) e tabelas"
$cfg = @("-m", "app.scripts.configurar")
if ($Rede) { $cfg += "--rede" }
if ($SemPerguntas) { $cfg += "--sem-perguntas" }
Rodar $Py $cfg $Backend
try { Rodar $Py @("-m", "alembic", "upgrade", "head") $Backend }
catch { Falha "Nao consegui criar as tabelas. Veja a mensagem acima." }
$seed = @("-m", "app.scripts.seed"); if ($Demo) { $seed += "--demo" }
Rodar $Py $seed $Backend

if ($precisaCompilar) {
    Etapa 5 "Compilando a tela (frontend\dist)"
    Rodar "npm" @("ci", "--no-audit", "--no-fund") $Frontend
    Rodar "npm" @("run", "build") $Frontend
    Set-Content -Path $marca -Value $versaoApp -Encoding ASCII
} else {
    Etapa 5 "Tela ja compilada (versao $versaoApp)"
}

# ---------------------------------------------------------------------------
# 6. Atalhos e firewall
# ---------------------------------------------------------------------------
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
$atalhoPrincipal = Join-Path $desk "ControleEntrega.lnk"
Atalho $atalhoPrincipal $Pyw "`"$pyw`"" "ControleEntrega - expedicao com rastreio por palete"
Atalho (Join-Path $menu "ControleEntrega.lnk") $Pyw "`"$pyw`"" "ControleEntrega - expedicao com rastreio por palete"
Atalho (Join-Path $menu "Parar ControleEntrega.lnk") "powershell.exe" "-ExecutionPolicy Bypass -WindowStyle Hidden -File `"$(Join-Path $Root 'Parar-ControleEntrega.ps1')`"" "Encerra o servidor do ControleEntrega"
$inicio = Join-Path ([Environment]::GetFolderPath("Startup")) "ControleEntrega.lnk"
if ($IniciarComWindows) { Atalho $inicio $Pyw "`"$pyw`"" "ControleEntrega (inicia com o Windows)" }

$porta = "8000"
foreach ($l in (Get-Content $ArqEnv -ErrorAction SilentlyContinue)) { if ($l -match "^\s*PORT\s*=\s*(\d+)") { $porta = $Matches[1] } }

if ($Rede) {
    Etapa 7 "Firewall (porta $porta)"
    $regra = Get-NetFirewallRule -DisplayName "ControleEntrega" -ErrorAction SilentlyContinue
    if ($regra) { Remove-NetFirewallRule -DisplayName "ControleEntrega" }
    New-NetFirewallRule -DisplayName "ControleEntrega" -Direction Inbound -Protocol TCP -LocalPort $porta -Action Allow -Profile Private,Domain | Out-Null
    Write-Host "  Porta $porta liberada (redes privadas/dominio)."
}

# ---------------------------------------------------------------------------
# 8. Prova de vida: liga o servidor, espera o /health dizer "banco ok" e desliga.
# So diz "Pronto" se isso passar - nada de "instalou mas nao abre".
# ---------------------------------------------------------------------------
Etapa 8 "Conferindo se o sistema sobe"
$teste = Start-Process $Py -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", $porta) `
    -WorkingDirectory $Backend -WindowStyle Hidden -PassThru
$vivo = $false
for ($i = 0; $i -lt 60 -and -not $teste.HasExited; $i++) {
    try {
        $h = Invoke-RestMethod "http://127.0.0.1:$porta/health" -TimeoutSec 2
        if ($h.banco -eq "ok") { $vivo = $true; break }
    } catch { }
    Start-Sleep -Seconds 1
}
if (-not $teste.HasExited) { Stop-Process -Id $teste.Id -Force -ErrorAction SilentlyContinue }
if (-not $vivo) { Falha "O servidor nao respondeu em 60 s. Rode o atalho e veja logs\backend.log." }
Write-Host "  Servidor respondeu: versao $($h.version), banco ok." -ForegroundColor Green

Write-Host ""
Write-Host "=== Pronto! ===" -ForegroundColor Green
Write-Host "Neste PC:  http://localhost:$porta  (atalho 'ControleEntrega' na Area de Trabalho)"
if ($Rede) {
    $ips = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" }
    foreach ($ip in $ips) { Write-Host "Outros PCs: http://$($ip.IPAddress):$porta  (use no Instalar-Cliente)" }
}
Write-Host "Login inicial: o ADMIN_EMAIL / ADMIN_PASSWORD do backend\.env (troque a senha no 1o acesso)."
if ($senhaAdmin) {
    Write-Host "A senha do superusuario do PostgreSQL ficou em backend\SENHA-POSTGRES.txt: guarde-a e apague o arquivo." -ForegroundColor Yellow
}
if (-not $SemPerguntas -and (Perguntar "Abrir o sistema agora?" $true)) {
    # Abre pelo Explorer: assim o servidor roda como VOCE, nao como administrador
    # (senao o atalho 'Parar' de um usuario comum nao conseguiria encerra-lo).
    Start-Process explorer.exe -ArgumentList "`"$atalhoPrincipal`""
}
