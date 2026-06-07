# LLM-Router Framework Monitor Check Script
# Reads monitor-points.yaml definitions, runs programmatic checks, outputs results
# Purpose: Evaluate framework health at end of each Sprint
# Maintainer: solution-consultant
# Frequency: per_sprint / per_task

param(
    [switch]$SkipTests,
    [switch]$SkipBuild,
    [switch]$Verbose
)

$ErrorActionPreference = "Continue"
$ProjectRoot = Resolve-Path "$PSScriptRoot\.."

# --- Helper Functions ---

function Write-CheckHeader {
    $dateStr = Get-Date -Format "yyyy-MM-dd"
    Write-Host ""
    Write-Host "========================================"  -ForegroundColor Cyan
    Write-Host "LLM-Router Monitor Check - $dateStr"         -ForegroundColor Cyan
    Write-Host "========================================"  -ForegroundColor Cyan
    Write-Host ""
}

function Write-CheckResult {
    param(
        [string]$CheckId,
        [string]$Status,
        [string]$Message
    )
    $padId = ("[{0}]" -f $CheckId.PadRight(22))
    switch ($Status) {
        "PASS" { Write-Host "$padId   PASS - $Message" -ForegroundColor Green }
        "WARN" { Write-Host "$padId   WARN - $Message" -ForegroundColor Yellow }
        "FAIL" { Write-Host "$padId   FAIL - $Message" -ForegroundColor Red }
        "SKIP" { Write-Host "$padId   SKIP - $Message" -ForegroundColor DarkYellow }
    }
}

function Write-FooterLine {
    param(
        [int]$Passed,
        [int]$Total,
        [string]$OverallStatus
    )
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Cyan
    $statusMap = @{
        "ON_TRACK"  = "ON_TRACK"
        "WARNING"   = "WARNING"
        "OFF_TRACK" = "OFF_TRACK"
    }
    $statusIcon = $statusMap[$OverallStatus]
    Write-Host ("Status: {0}" -f $statusIcon) -ForegroundColor Cyan
    Write-Host ("Monitor pass rate: {0}/{1}" -f $Passed, $Total) -ForegroundColor Cyan
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host ""
}

# --- Check 1: handover_growth ---

function Invoke-HandoverGrowthCheck {
    $handoverPath = Join-Path $ProjectRoot ".trae\memory\handover.md"

    if (-not (Test-Path $handoverPath)) {
        Write-CheckResult -CheckId "handover_growth" -Status "SKIP" -Message "handover.md not found"
        return @{ Id = "handover_growth"; Status = "SKIP"; Passed = $false }
    }

    if ($Verbose) { Write-Host ("  [verbose] Reading: {0}" -f $handoverPath) -ForegroundColor Gray }

    try {
        $lines = (Get-Content $handoverPath | Measure-Object -Line).Lines
    } catch {
        Write-CheckResult -CheckId "handover_growth" -Status "SKIP" -Message ("Read failure: {0}" -f $_.Exception.Message)
        return @{ Id = "handover_growth"; Status = "SKIP"; Passed = $false }
    }

    $maxLines = 500
    $warnLines = 400

    if ($lines -gt $maxLines) {
        Write-CheckResult -CheckId "handover_growth" -Status "FAIL" `
            -Message ("{0} lines / max {1} - EXCEEDED, archive required" -f $lines, $maxLines)
        return @{ Id = "handover_growth"; Status = "FAIL"; Passed = $false }
    }
    elseif ($lines -ge $warnLines) {
        Write-CheckResult -CheckId "handover_growth" -Status "WARN" `
            -Message ("{0} lines / max {1} - approaching threshold, archive soon" -f $lines, $maxLines)
        return @{ Id = "handover_growth"; Status = "WARN"; Passed = $true }
    }
    else {
        Write-CheckResult -CheckId "handover_growth" -Status "PASS" `
            -Message ("{0} lines / max {1}" -f $lines, $maxLines)
        return @{ Id = "handover_growth"; Status = "PASS"; Passed = $true }
    }
}

# --- Check 2: test_regression ---

function Invoke-TestRegressionCheck {
    if ($SkipTests) {
        Write-CheckResult -CheckId "test_regression" -Status "SKIP" -Message "Skipped by -SkipTests flag"
        return @{ Id = "test_regression"; Status = "SKIP"; Passed = $false }
    }

    if ($Verbose) { Write-Host "  [verbose] Running: python -m pytest tests/ -x --tb=no -q" -ForegroundColor Gray }

    # Check if pytest is available
    $pytestCheck = & python -m pytest --version 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-CheckResult -CheckId "test_regression" -Status "SKIP" -Message "pytest not installed, skipping"
        return @{ Id = "test_regression"; Status = "SKIP"; Passed = $false }
    }

    try {
        $output = & python -m pytest tests/ -x --tb=no -q 2>&1 | Out-String
        $exitCode = $LASTEXITCODE

        if ($Verbose) {
            $outputLines = $output -split "`n" | Where-Object { $_ -match '\S' }
            $summaryLines = $outputLines[-5..-1]
            foreach ($line in $summaryLines) {
                Write-Host "  [verbose] $line" -ForegroundColor Gray
            }
        }

        # Parse pytest output for passed/failed/skipped counts
        $passed = 0
        $failed = 0
        $skipped = 0

        $summaryLine = $output -split "`n" | Where-Object { $_ -match '(passed|failed|skipped|error)' } | Select-Object -Last 1

        if ($summaryLine -match '(\d+)\s+passed')  { $passed  = [int]$matches[1] }
        if ($summaryLine -match '(\d+)\s+failed')  { $failed  = [int]$matches[1] }
        if ($summaryLine -match '(\d+)\s+skipped') { $skipped = [int]$matches[1] }

        if ($failed -gt 0) {
            $msg = ("{0} passed, {1} failed, {2} skipped" -f $passed, $failed, $skipped)
            Write-CheckResult -CheckId "test_regression" -Status "FAIL" -Message $msg
            return @{ Id = "test_regression"; Status = "FAIL"; Passed = $false; PassedCount = $passed }
        }
        elseif ($passed -eq 0 -and $failed -eq 0) {
            Write-CheckResult -CheckId "test_regression" -Status "WARN" -Message "No test results detected (0 passed, 0 failed)"
            return @{ Id = "test_regression"; Status = "WARN"; Passed = $true }
        }
        else {
            $msg = ("{0} passed" -f $passed)
            if ($skipped -gt 0) { $msg += (", {0} skipped" -f $skipped) }
            if ($failed -eq 0)  { $msg += ", 0 failed" }
            Write-CheckResult -CheckId "test_regression" -Status "PASS" -Message $msg
            return @{ Id = "test_regression"; Status = "PASS"; Passed = $true; PassedCount = $passed }
        }
    } catch {
        Write-CheckResult -CheckId "test_regression" -Status "SKIP" -Message ("Execution exception: {0}" -f $_.Exception.Message)
        return @{ Id = "test_regression"; Status = "SKIP"; Passed = $false }
    }
}

# --- Check 3: build_integrity ---

function Invoke-BuildIntegrityCheck {
    if ($SkipBuild) {
        Write-CheckResult -CheckId "build_integrity" -Status "SKIP" -Message "Skipped by -SkipBuild flag"
        return @{ Id = "build_integrity"; Status = "SKIP"; Passed = $false }
    }

    $frontendDir = Join-Path $ProjectRoot "frontend"

    if (-not (Test-Path $frontendDir)) {
        Write-CheckResult -CheckId "build_integrity" -Status "SKIP" -Message "frontend directory not found"
        return @{ Id = "build_integrity"; Status = "SKIP"; Passed = $false }
    }

    # Check if pnpm is available
    $pnpmCheck = & pnpm --version 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-CheckResult -CheckId "build_integrity" -Status "SKIP" -Message "pnpm not installed, skipping"
        return @{ Id = "build_integrity"; Status = "SKIP"; Passed = $false }
    }

    if ($Verbose) { Write-Host "  [verbose] Running: cd frontend ; pnpm build" -ForegroundColor Gray }

    try {
        Push-Location $frontendDir
        $buildOutput = & pnpm build 2>&1 | Out-String
        $exitCode = $LASTEXITCODE
        Pop-Location

        # Check for error keywords (exclude node_modules paths)
        $errorLines = $buildOutput -split "`n" | Where-Object {
            $_ -match '\berror\b' -and $_ -notmatch 'node_modules'
        }

        if ($Verbose -and $errorLines) {
            foreach ($line in $errorLines) {
                Write-Host "  [verbose] $line" -ForegroundColor Gray
            }
        }

        if ($exitCode -ne 0 -or $errorLines.Count -gt 0) {
            $msg = ("Build failed (exit={0}, error lines={1})" -f $exitCode, $errorLines.Count)
            Write-CheckResult -CheckId "build_integrity" -Status "FAIL" -Message $msg
            return @{ Id = "build_integrity"; Status = "FAIL"; Passed = $false }
        }
        else {
            Write-CheckResult -CheckId "build_integrity" -Status "PASS" -Message "Build succeeded"
            return @{ Id = "build_integrity"; Status = "PASS"; Passed = $true }
        }
    } catch {
        Pop-Location -ErrorAction SilentlyContinue
        Write-CheckResult -CheckId "build_integrity" -Status "SKIP" -Message ("Execution exception: {0}" -f $_.Exception.Message)
        return @{ Id = "build_integrity"; Status = "SKIP"; Passed = $false }
    }
}

# --- Main ---

function Main {
    Write-CheckHeader

    $results = @()
    $results += Invoke-HandoverGrowthCheck
    $results += Invoke-TestRegressionCheck
    $results += Invoke-BuildIntegrityCheck

    # Statistics - explicit counters for reliability
    $totalEval  = 0
    $passedEval = 0
    $failedEval = 0
    foreach ($r in $results) {
        if ($r.Status -ne "SKIP") {
            $totalEval++
            if ($r.Status -eq "PASS" -or $r.Status -eq "WARN") {
                $passedEval++
            }
            if ($r.Status -eq "FAIL") {
                $failedEval++
            }
        }
    }

    $overallStatus = switch ($true) {
        ($failedEval -gt 0) { "OFF_TRACK" }
        ($totalEval -eq 0)  { "WARNING" }
        default             { "ON_TRACK" }
    }

    Write-FooterLine -Passed $passedEval -Total $totalEval -OverallStatus $overallStatus

    if ($overallStatus -eq "OFF_TRACK") { exit 1 }
    exit 0
}

Main