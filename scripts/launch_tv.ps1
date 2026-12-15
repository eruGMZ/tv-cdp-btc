# launch_tv.ps1 — Lanzar TradingView Desktop con CDP en puerto 9222
# NO usar Invoke-CommandInDesktopPackage (falla con 0x800704C7 en MSIX)
# Shell.Application COM funciona sin Admin

param(
    [int]$WaitSeconds = 8,
    [switch]$SkipVerify
)

Write-Host "Lanzando TradingView con CDP (puerto 9222)..." -ForegroundColor Cyan

$shell = New-Object -ComObject Shell.Application
$shell.ShellExecute(
    "shell:AppsFolder\TradingView.Desktop_n534cwy3pjxzj!TradingView.Desktop",
    "--remote-debugging-port=9222",
    "",
    "open",
    1
)

if (-not $SkipVerify) {
    Write-Host "Esperando $WaitSeconds segundos para que cargue..." -ForegroundColor Gray
    Start-Sleep -Seconds $WaitSeconds

    $ok = $false
    for ($i = 1; $i -le 5; $i++) {
        try {
            $r = Invoke-WebRequest -Uri "http://localhost:9222/json" -UseBasicParsing -TimeoutSec 3
            $tabs = ($r.Content | ConvertFrom-Json).Count
            Write-Host "CDP OK — $tabs tabs activos" -ForegroundColor Green
            $ok = $true
            break
        } catch {
            Write-Host "Intento $i/5 — CDP no responde aun, esperando 3s..." -ForegroundColor Yellow
            Start-Sleep -Seconds 3
        }
    }

    if (-not $ok) {
        Write-Host "ERROR: CDP no respondio tras 5 intentos" -ForegroundColor Red
        exit 1
    }
}

Write-Host "TradingView listo." -ForegroundColor Green
