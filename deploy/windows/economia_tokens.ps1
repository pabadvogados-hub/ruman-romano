# Instala o RTK (github.com/rtk-ai/rtk, edicao oss, Apache-2.0) para o Claude Code gastar menos tokens com saida de comando.
# Rodar:     powershell -ExecutionPolicy Bypass -File deploy\windows\economia_tokens.ps1
# Desfazer:  rtk init -g --uninstall   e apagar a pasta %LOCALAPPDATA%\Programs\rtk
param([switch]$SemPath)   # -SemPath: nao altera o PATH do usuario (teste)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = 'Tls12'
$versao = 'v1.4.0'
$soma = '21b784caca5ade58b7db59ef91cd57d6ba453fe16f4416d47351526b0f65ae37'
$destino = Join-Path $env:LOCALAPPDATA 'Programs\rtk'
$zip = Join-Path $env:TEMP ("rtk-" + [guid]::NewGuid() + ".zip")
Invoke-WebRequest -UseBasicParsing -OutFile $zip "https://github.com/rtk-ai/rtk/releases/download/$versao/rtk-oss-x86_64-pc-windows-msvc.zip"
if ((Get-FileHash $zip -Algorithm SHA256).Hash.ToLower() -ne $soma) { throw 'Arquivo diferente do esperado. Nada foi instalado.' }
New-Item -ItemType Directory -Force $destino | Out-Null
Expand-Archive -Force $zip $destino
$env:Path = "$destino;$env:Path"
if (-not $SemPath) {
    $atual = [Environment]::GetEnvironmentVariable('Path', 'User')
    if (($atual -split ';') -notcontains $destino) {
        [Environment]::SetEnvironmentVariable('Path', ("$atual;$destino").Trim(';'), 'User')
    }
}
& "$destino\rtk.exe" init -g --agent claude --auto-patch
if ($LASTEXITCODE -ne 0) { throw 'O RTK foi copiado, mas nao conseguiu ligar o gancho no Claude Code.' }
Write-Host 'Pronto. Reinicie o Claude Code. Para ver a economia: rtk gain'
