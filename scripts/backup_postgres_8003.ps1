<#
.SYNOPSIS
    Backup diario consistente e somente leitura do PostgreSQL da instancia barbearia-uso-real (porta 8003).
    Nao le .env, nao altera o banco e mantem automaticamente os ultimos 14 backups com hash SHA-256.
#>
param(
    [int]$RetencaoDias = 14,
    [string]$ContainerDb = "barbearia-uso-real-db-1"
)

$ErrorActionPreference = "Stop"

$destinoBase = Join-Path $env:LOCALAPPDATA "BarbeariaBackups\diario"
if (-not (Test-Path $destinoBase)) {
    New-Item -ItemType Directory -Path $destinoBase -Force | Out-Null
}
$logPath = Join-Path $destinoBase "backup.log"

function Escrever-Log {
    param([string]$Mensagem)
    $linha = "{0} - {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Mensagem
    Add-Content -Path $logPath -Value $linha -Encoding UTF8
    Write-Output $linha
}

try {
    $estado = (& docker --context desktop-linux inspect --format "{{.State.Running}}" $ContainerDb 2>$null)
    if ($LASTEXITCODE -ne 0 -or $estado.Trim() -ne "true") {
        Escrever-Log "AVISO: Container $ContainerDb nao esta em execucao; backup adiado."
        exit 2
    }

    $carimbo = Get-Date -Format "yyyyMMdd-HHmmss"
    $arquivoTmp = Join-Path $destinoBase "barbearia-$carimbo.dump.tmp"
    $arquivoFinal = Join-Path $destinoBase "barbearia-$carimbo.dump"
    $arquivoHash = "$arquivoFinal.sha256"

    $cmdDump = 'export PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=60000"; exec pg_dump --format=custom --no-owner --no-acl -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = "docker"
    $psi.Arguments = "--context desktop-linux exec $ContainerDb sh -c `"$($cmdDump.Replace('"', '\"'))`""
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true

    $proc = [System.Diagnostics.Process]::Start($psi)
    $fs = [System.IO.File]::Open($arquivoTmp, [System.IO.FileMode]::CreateNew, [System.IO.FileAccess]::Write)
    try {
        $proc.StandardOutput.BaseStream.CopyTo($fs)
    } finally {
        $fs.Dispose()
    }
    $stderr = $proc.StandardError.ReadToEnd()
    $proc.WaitForExit()

    if ($proc.ExitCode -ne 0) {
        if (Test-Path $arquivoTmp) { Remove-Item $arquivoTmp -Force }
        throw "pg_dump falhou (exit=$($proc.ExitCode)): $stderr"
    }

    # Confirma assinatura binaria PGDMP
    $header = New-Object byte[] 5
    $rfs = [System.IO.File]::OpenRead($arquivoTmp)
    try {
        [void]$rfs.Read($header, 0, 5)
    } finally {
        $rfs.Dispose()
    }
    if ([System.Text.Encoding]::ASCII.GetString($header) -ne "PGDMP") {
        Remove-Item $arquivoTmp -Force
        throw "Arquivo gerado nao possui cabecalho PGDMP valido."
    }

    Move-Item -Path $arquivoTmp -Destination $arquivoFinal -Force
    $hash = (Get-FileHash -Path $arquivoFinal -Algorithm SHA256).Hash.ToLowerInvariant()
    Set-Content -Path $arquivoHash -Value "$hash  $(Split-Path -Leaf $arquivoFinal)" -Encoding ASCII
    $bytes = (Get-Item $arquivoFinal).Length

    # Retencao: mantem os ultimos $RetencaoDias backups validos
    $arquivos = Get-ChildItem -Path $destinoBase -Filter "barbearia-*.dump" | Sort-Object LastWriteTimeUtc -Descending
    if ($arquivos.Count -gt $RetencaoDias) {
        $arquivos | Select-Object -Skip $RetencaoDias | ForEach-Object {
            Remove-Item $_.FullName -Force -ErrorAction SilentlyContinue
            $hFile = "$($_.FullName).sha256"
            if (Test-Path $hFile) { Remove-Item $hFile -Force -ErrorAction SilentlyContinue }
        }
    }

    Escrever-Log "OK: Backup salvo ($arquivoFinal, $bytes bytes, sha256=$hash, retencao=$RetencaoDias)."
    exit 0
} catch {
    Escrever-Log "ERRO: $($_.Exception.Message)"
    exit 1
}
