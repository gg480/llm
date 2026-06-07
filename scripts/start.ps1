param(
    [ValidateSet("full", "lite", "web")]
    [string]$Mode = "full"
)

$ProjectDir = Split-Path -Parent $PSScriptRoot
$ErrorActionPreference = "Stop"

function Write-Status {
    param([string]$Msg, [string]$Color = "Green")
    Write-Host "[$((Get-Date).ToString('HH:mm:ss'))] $Msg" -ForegroundColor $Color
}

function Test-Ollama {
    $proc = Get-Process ollama -ErrorAction SilentlyContinue
    if (-not $proc) {
        Write-Status "Ollama not running, starting..." -Color Yellow
        $ollamaPath = "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"
        if (Test-Path $ollamaPath) {
            Start-Process -FilePath $ollamaPath -WindowStyle Hidden
            Start-Sleep -Seconds 3
        } else {
            Write-Status "Ollama not installed, skip local models" -Color Red
            return $false
        }
    }
    Write-Status "Ollama running" -Color Green
    return $true
}

function Start-LiteLLM {
    $proc = Get-Process litellm -ErrorAction SilentlyContinue
    if ($proc) {
        Write-Status "LiteLLM already running (PID: $($proc.Id))" -Color Cyan
        return
    }
    $litellmConfig = Join-Path $ProjectDir "backend\litellm_config.yaml"
    if (-not (Test-Path $litellmConfig)) {
        Write-Status "LiteLLM config not found: $litellmConfig" -Color Red
        return
    }
    $logDir = Join-Path $env:USERPROFILE ".llm-router\logs"
    New-Item -ItemType Directory -Force -Path $logDir | Out-Null
    $logFile = Join-Path $logDir "litellm.log"
    Write-Status "Starting LiteLLM proxy (port 4000)..." -Color Yellow
    $startInfo = New-Object System.Diagnostics.ProcessStartInfo
    $startInfo.FileName = "litellm"
    $startInfo.Arguments = "--config `"$litellmConfig`" --port 4000 --num_workers 1"
    $startInfo.WorkingDirectory = $ProjectDir
    $startInfo.UseShellExecute = $false
    $startInfo.RedirectStandardOutput = $true
    $startInfo.RedirectStandardError = $true
    $startInfo.CreateNoWindow = $true
    $startInfo.EnvironmentVariables["PYTHONUTF8"] = "1"
    $proc = [System.Diagnostics.Process]::Start($startInfo)
    Start-Sleep -Seconds 3
    if (-not $proc.HasExited) {
        Write-Status "LiteLLM proxy started (PID: $($proc.Id))" -Color Green
    } else {
        Write-Status "LiteLLM start failed, check log: $logFile" -Color Red
    }
}

function Start-Backend {
    $proc = Get-Process python -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -match "uvicorn" }
    if ($proc) {
        Write-Status "Backend API already running (PID: $($proc.Id))" -Color Cyan
        return
    }
    $logDir = Join-Path $env:USERPROFILE ".llm-router\logs"
    New-Item -ItemType Directory -Force -Path $logDir | Out-Null
    $logFile = Join-Path $logDir "backend.log"
    Write-Status "Starting Backend API (port 9433)..." -Color Yellow
    $startInfo = New-Object System.Diagnostics.ProcessStartInfo
    $startInfo.FileName = "python"
    $startInfo.Arguments = "-m uvicorn backend.api.server:app --host 0.0.0.0 --port 9433"
    $startInfo.WorkingDirectory = $ProjectDir
    $startInfo.UseShellExecute = $false
    $startInfo.RedirectStandardOutput = $true
    $startInfo.RedirectStandardError = $true
    $startInfo.CreateNoWindow = $true
    $proc = [System.Diagnostics.Process]::Start($startInfo)
    Start-Sleep -Seconds 2
    if (-not $proc.HasExited) {
        Write-Status "Backend API started (PID: $($proc.Id))" -Color Green
    } else {
        Write-Status "Backend API start failed" -Color Red
    }
}

function Show-Summary {
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host "  LLM-Router Service Status" -ForegroundColor Cyan
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host "  Ollama:       http://localhost:11434" -ForegroundColor White
    Write-Host "  Backend API:  http://localhost:9433 (autoRunning entry)" -ForegroundColor White
    Write-Host "  API Docs:     http://localhost:9433/docs" -ForegroundColor White
    Write-Host "  Web UI:       http://localhost:9433" -ForegroundColor White
    Write-Host ""
    Write-Host "  Trae config (autoRunning single model proxy):" -ForegroundColor Yellow
    Write-Host "    URL:  http://localhost:9433/v1" -ForegroundColor Gray
    Write-Host "    Key:  (any value)" -ForegroundColor Gray
    Write-Host "    Model: autoRunning" -ForegroundColor Gray
    Write-Host ""
    Write-Host "  Management:" -ForegroundColor Yellow
    Write-Host "    Check status: Get-Process | Where-Object { `$_.ProcessName -match 'ollama|python' }" -ForegroundColor Gray
    Write-Host "    Stop all:     Stop-Process -Name ollama,python -Force" -ForegroundColor Gray
    Write-Host "========================================" -ForegroundColor Cyan
}

switch ($Mode) {
    "full" {
        Write-Status "Starting full mode: Ollama + LiteLLM + Backend" -Color Cyan
        Test-Ollama
        Start-LiteLLM
        Start-Backend
        Show-Summary
    }
    "lite" {
        Write-Status "Starting lite mode: Backend API only" -Color Cyan
        Start-Backend
        Write-Host ""
        Write-Host "  Backend API:  http://localhost:9433" -ForegroundColor White
        Write-Host "  Web UI:       http://localhost:9433" -ForegroundColor White
    }
    "web" {
        Write-Status "Starting web mode: Ollama + Backend (no LiteLLM)" -Color Cyan
        Test-Ollama
        Start-Backend
        Write-Host ""
        Write-Host "  Ollama:       http://localhost:11434" -ForegroundColor White
        Write-Host "  Backend API:  http://localhost:9433" -ForegroundColor White
    }
}
