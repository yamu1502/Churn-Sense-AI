# Launcher for the Churn Sense AI platform (runs setup inside the app folder)
$platformDir = Join-Path $PSScriptRoot "AI-Based Customer Churn Prediction Platform"
if (-not (Test-Path $platformDir)) {
    Write-Host "Could not find: $platformDir" -ForegroundColor Red
    exit 1
}

& powershell -ExecutionPolicy Bypass -File (Join-Path $platformDir "setup-and-run.ps1")
