# Churn Sense AI - One-click local setup for student laptops
# Usage: Right-click -> Run with PowerShell
#    OR:  powershell -ExecutionPolicy Bypass -File .\setup-and-run.ps1

#Requires -Version 5.1

$ErrorActionPreference = "Stop"

function Write-Step([string]$Message) {
    Write-Host ""
    Write-Host "==> $Message" -ForegroundColor Cyan
}

function Write-Ok([string]$Message) {
    Write-Host "    [OK] $Message" -ForegroundColor Green
}

function Write-Warn([string]$Message) {
    Write-Host "    [WARN] $Message" -ForegroundColor Yellow
}

function Write-Fail([string]$Message) {
    Write-Host "    [ERROR] $Message" -ForegroundColor Red
}

function Test-Command([string]$Name) {
    return $null -ne (Get-Command $Name -ErrorAction SilentlyContinue)
}

function Get-PythonCommand {
    $candidates = @("py", "python", "python3")
    foreach ($cmd in $candidates) {
        if (-not (Test-Command $cmd)) { continue }
        try {
            $version = & $cmd -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>$null
            if ($version -and [version]$version -ge [version]"3.9") {
                return @{ Command = $cmd; Version = $version }
            }
        }
        catch { }
    }
    return $null
}

function Install-Python {
    Write-Step "Python not found. Attempting to install Python 3.12 via winget..."
    if (-not (Test-Command "winget")) {
        throw "Python 3.9+ is required. Install from https://www.python.org/downloads/ and run this script again."
    }

    winget install --id Python.Python.3.12 -e --accept-source-agreements --accept-package-agreements
    $env:Path = [System.Environment]::GetEnvironmentVariable("Path", "Machine") + ";" +
                [System.Environment]::GetEnvironmentVariable("Path", "User")

    Start-Sleep -Seconds 3
    $python = Get-PythonCommand
    if (-not $python) {
        throw "Python was installed but is not available yet. Close this window, open a new PowerShell, and run the script again."
    }
    return $python
}

function Invoke-VenvPython([string[]]$Arguments) {
    $pythonExe = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
    if (-not (Test-Path $pythonExe)) {
        throw "Virtual environment Python not found at $pythonExe"
    }
    & $pythonExe @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Command failed: python $($Arguments -join ' ')"
    }
}

$ProjectRoot = $PSScriptRoot
Set-Location $ProjectRoot

Write-Host ""
Write-Host "============================================================" -ForegroundColor Magenta
Write-Host "  Churn Sense AI - Local Setup & Run" -ForegroundColor Magenta
Write-Host "  AI Customer Churn Prediction Platform" -ForegroundColor Magenta
Write-Host "============================================================" -ForegroundColor Magenta

Write-Step "Checking Python installation..."
$pythonInfo = Get-PythonCommand
if (-not $pythonInfo) {
    $pythonInfo = Install-Python
}
Write-Ok "Using Python $($pythonInfo.Version) ($($pythonInfo.Command))"

$venvPath = Join-Path $ProjectRoot ".venv"
if (Test-Path $venvPath) {
    Write-Step "Removing existing virtual environment..."
    Remove-Item -LiteralPath $venvPath -Recurse -Force
    Write-Ok "Old .venv removed"
}

Write-Step "Creating new virtual environment (.venv)..."
& $pythonInfo.Command -m venv $venvPath
Write-Ok "Virtual environment created"

Write-Step "Upgrading pip..."
Invoke-VenvPython @("-m", "pip", "install", "--upgrade", "pip")
Write-Ok "pip upgraded"

$requirementsFile = Join-Path $ProjectRoot "requirements.txt"
if (-not (Test-Path $requirementsFile)) {
    throw "requirements.txt not found in $ProjectRoot"
}

Write-Step "Installing Python dependencies (Flask, scikit-learn, pandas, etc.)..."
Invoke-VenvPython @("-m", "pip", "install", "-r", $requirementsFile)
Write-Ok "All dependencies installed locally in .venv"

Write-Step "Training ML model (Random Forest) on local dataset..."
Invoke-VenvPython @("train_model.py")
if (-not (Test-Path (Join-Path $ProjectRoot "churn_model.pkl"))) {
    throw "Model training did not produce churn_model.pkl"
}
Write-Ok "churn_model.pkl ready for real-time predictions"

Write-Step "Starting Churn Sense AI web application..."
Write-Host ""
Write-Host "    Open in browser: http://127.0.0.1:5000" -ForegroundColor Yellow
Write-Host "    Press Ctrl+C in this window to stop the server." -ForegroundColor DarkGray
Write-Host ""

Start-Sleep -Seconds 2
Start-Process "http://127.0.0.1:5000"

Invoke-VenvPython @("app.py")
