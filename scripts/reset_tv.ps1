# reset_tv.ps1 — Kill + relaunch TradingView (quita popups de upgrade y app colgada)
# Conserva: layout, indicadores, símbolo (guardados en nube TV)
# Pierde: drawings de sesión sin guardar

param(
    [int]$WaitAfterKill = 2,
    [int]$WaitAfterLaunch = 8
)

Write-Host "Reiniciando TradingView..." -ForegroundColor Yellow

# 1. Matar proceso
$procs = Get-Process -Name "TradingView" -ErrorAction SilentlyContinue
if ($procs) {
    Stop-Process -Name "TradingView" -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds $WaitAfterKill
    Write-Host "Proceso terminado." -ForegroundColor Gray
} else {
    Write-Host "TradingView no estaba corriendo." -ForegroundColor Gray
}

# 2. Relanzar con CDP
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
& "$scriptDir\launch_tv.ps1" -WaitSeconds $WaitAfterLaunch

Write-Host "Reset completo." -ForegroundColor Green
