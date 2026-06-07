param(
    [switch]$Uninstall
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $PSCommandPath
$ProjectDir = Split-Path -Parent $ScriptDir
$Nssm = Join-Path $ScriptDir "nssm.exe"
$Python = (Get-Command python).Source

if (-not (Test-Path $Nssm)) {
    Write-Host "[ERROR] nssm.exe not found: $Nssm" -ForegroundColor Red
    exit 1
}

$env:DEEPSEEK_API_KEY = [Environment]::GetEnvironmentVariable("DEEPSEEK_API_KEY", "User")
if (-not $env:DEEPSEEK_API_KEY) {
    $env:DEEPSEEK_API_KEY = [Environment]::GetEnvironmentVariable("DEEPSEEK_API_KEY", "Machine")
}
if (-not $env:DEEPSEEK_API_KEY) {
    Write-Host "[WARN] DEEPSEEK_API_KEY not set, cloud model routing unavailable" -ForegroundColor Yellow
}

function Write-Step {
    param([string]$Msg)
    Write-Host "---> $Msg" -ForegroundColor Cyan
}

function Install-OneService {
    param(
        [string]$Name,
        [string]$DisplayName,
        [string]$Description,
        [string]$Exe,
        [string]$Args,
        [string]$WorkDir,
        [string[]]$DependsOn
    )

    Write-Step "Installing service: $DisplayName"

    & $Nssm install $Name $Exe --AppDirectory "$WorkDir" --AppParameters "$Args" --DisplayName "$DisplayName" --Description "$Description" --Startup auto --AppExit Restart --AppThreshold 3 --AppStopMethodSkip 0 --AppStopMethodConsole 3000 --AppStopMethodWindow 3000 --AppStdout "$WorkDir\logs\$Name-stdout.log" --AppStderr "$WorkDir\logs\$Name-stderr.log"

    if ($DependsOn) {
        $depStr = $DependsOn -join ","
        & $Nssm set $Name DependOnService $depStr
    }

    & $Nssm set $Name AppEnvironmentExtra "DEEPSEEK_API_KEY=$env:DEEPSEEK_API_KEY;PYTHONUTF8=1"

    Write-Host "  [OK] $DisplayName registered" -ForegroundColor Green
}

function Remove-OneService {
    param([string]$Name, [string]$DisplayName)
    $existing = & $Nssm status $Name 2>$null
    if ($LASTEXITCODE -eq 0) {
        Write-Step "Removing service: $DisplayName"
        & $Nssm stop $Name 2>$null
        & $Nssm remove $Name confirm
        Write-Host "  [OK] $DisplayName removed" -ForegroundColor Green
    } else {
        Write-Host "  [SKIP] $DisplayName not installed" -ForegroundColor Gray
    }
}

$logDir = Join-Path $ProjectDir "logs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null

if ($Uninstall) {
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Yellow
    Write-Host "  Uninstall LLM-Router Windows Services" -ForegroundColor Yellow
    Write-Host "========================================" -ForegroundColor Yellow
    Remove-OneService "LLMRouter-Backend" "LLM-Router Backend"
    Remove-OneService "LLMRouter-LiteLLM" "LLM-Router LiteLLM Proxy"
    Write-Host ""
    Write-Host "[DONE] Services uninstalled" -ForegroundColor Green
    exit 0
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Install LLM-Router Windows Services" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Project: $ProjectDir" -ForegroundColor Gray
Write-Host "  Python:  $Python" -ForegroundColor Gray
Write-Host "  nssm:    $Nssm" -ForegroundColor Gray
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

Remove-OneService "LLMRouter-Backend" "LLM-Router Backend"
Remove-OneService "LLMRouter-LiteLLM" "LLM-Router LiteLLM Proxy"

Install-OneService `
    -Name "LLMRouter-LiteLLM" `
    -DisplayName "LLM-Router LiteLLM Proxy" `
    -Description "LLM-Router LiteLLM model proxy (port 4000)" `
    -Exe "litellm" `
    -Args "--config `"$ProjectDir\backend\litellm_config.yaml`" --port 4000 --num_workers 1" `
    -WorkDir "$ProjectDir"

Install-OneService `
    -Name "LLMRouter-Backend" `
    -DisplayName "LLM-Router Backend API" `
    -Description "LLM-Router Backend API + autoRunning model proxy + scribe (port 9433)" `
    -Exe $Python `
    -Args "-m uvicorn backend.api.server:app --host 0.0.0.0 --port 9433" `
    -WorkDir $ProjectDir `
    -DependsOn @("LLMRouter-LiteLLM")

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Installation Complete!" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Start services:" -ForegroundColor Yellow
Write-Host "  net start LLMRouter-LiteLLM" -ForegroundColor White
Write-Host "  net start LLMRouter-Backend" -ForegroundColor White
Write-Host ""
Write-Host "Stop services:" -ForegroundColor Yellow
Write-Host "  net stop LLMRouter-Backend" -ForegroundColor White
Write-Host "  net stop LLMRouter-LiteLLM" -ForegroundColor White
Write-Host ""
Write-Host "Uninstall:" -ForegroundColor Yellow
Write-Host "  powershell -File scripts\install-services.ps1 -Uninstall" -ForegroundColor White
Write-Host ""
Write-Host "Dashboard: http://localhost:9433" -ForegroundColor Green
